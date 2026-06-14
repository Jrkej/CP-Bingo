"""
CP Bingo — FastAPI application entry point.

All routes are mounted here in a single app for Vercel's Python runtime.
Vercel routes all /api/* requests to this handler.

Endpoints:
  POST /api/session/create    — Phase 1: validate + create session skeleton
  POST /api/session/{id}/build — Phase 2: fetch CF data + generate board
  GET  /api/session/{id}      — Get session status + metadata
  GET  /api/board/{id}        — Get full board state
  POST /api/poll/{id}         — Trigger solve detection for all users
  GET  /api/result/{id}       — Get final result
"""

import time
import uuid
import logging
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from api.db import get_db, engine, Base
from api.models import GameSession, BoardCell
from api.schemas import (
    SessionCreateRequest, SessionCreateResponse,
    BoardResponse, CellResponse, SessionStatusResponse,
    ResultResponse, PollResponse,
)
from api.services.codeforces import validate_handles, build_exclusion_set, CodeforcesAPIError
from api.services.problem_pool import build_pool, PoolTooSmallError
from api.services.board_service import generate_board, get_board_cells, get_scores
from api.services.poll_service import run_poll

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Create tables on startup (in production, use Alembic migrations instead)
# ---------------------------------------------------------------------------
Base.metadata.create_all(bind=engine)

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="CP Bingo API",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# POST /api/session/create
# ---------------------------------------------------------------------------
@app.post("/api/session/create", response_model=SessionCreateResponse)
def create_session(req: SessionCreateRequest, db: Session = Depends(get_db)):
    """
    Phase 1: Validate inputs and create a session skeleton.
    Does NOT build the board yet (that's Phase 2, /build).
    """
    # Check for duplicate handles across teams
    all_handles = [h.lower() for h in req.team_a + req.team_b]
    if len(all_handles) != len(set(all_handles)):
        raise HTTPException(400, "Same handle cannot appear on both teams")

    # Create session with 'initializing' status
    session_id = str(uuid.uuid4())
    session = GameSession(
        id=session_id,
        team_a=req.team_a,
        team_b=req.team_b,
        rating=req.rating,
        card_size=req.card_size,
        duration=req.duration,
        started_at=0,  # set during build phase
        status="initializing",
    )
    db.add(session)
    db.commit()

    return SessionCreateResponse(session_id=session_id, status="initializing")


# ---------------------------------------------------------------------------
# POST /api/session/{id}/build
# ---------------------------------------------------------------------------
@app.post("/api/session/{session_id}/build", response_model=BoardResponse)
def build_session(session_id: str, db: Session = Depends(get_db)):
    """
    Phase 2: Validate CF handles, build exclusion set, generate problem pool,
    create the board, and activate the session.
    """
    session = db.query(GameSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")
    if session.status not in ("initializing",):
        raise HTTPException(400, f"Session already in state: {session.status}")

    try:
        # Step 1: Validate all handles
        all_handles = list(session.team_a) + list(session.team_b)
        canonical = validate_handles(all_handles)

        # Normalise handles to canonical casing
        session.team_a = [canonical.get(h, h) for h in session.team_a]
        session.team_b = [canonical.get(h, h) for h in session.team_b]

        # Step 2: Build exclusion set (all previously attempted problems)
        exclusion = build_exclusion_set(
            [canonical.get(h, h) for h in all_handles]
        )

        # Step 3: Build problem pool in DB
        build_pool(
            session_id=session.id,
            rating_x=session.rating,
            exclusion_set=exclusion,
            card_size=session.card_size,
            db=db,
        )

        # Step 4: Generate the board
        started_at = int(time.time())
        session.started_at = started_at
        cells = generate_board(
            session_id=session.id,
            card_size=session.card_size,
            base_rating=session.rating,
            started_at=started_at,
            db=db,
        )

        # Step 5: Activate session
        session.status = "active"
        db.commit()

        # Build response
        cell_responses = [
            CellResponse(
                id=c.id, row=c.row, col=c.col,
                problem_id=c.problem_id, problem_url=c.problem_url,
                problem_name=c.problem_name, rating=c.rating,
                solved_by=c.solved_by, team=c.team,
                solved_at=c.solved_at, placed_at=c.placed_at,
                conqueror=getattr(c, "conqueror", None),
            )
            for c in cells
        ]

        return BoardResponse(
            session_id=session.id,
            status="active",
            started_at=started_at,
            duration=session.duration,
            card_size=session.card_size,
            scores={"A": 0, "B": 0},
            cells=cell_responses,
        )

    except CodeforcesAPIError as e:
        raise HTTPException(502, f"Codeforces API error: {str(e)}")
    except PoolTooSmallError as e:
        raise HTTPException(422, str(e))
    except Exception as e:
        logger.exception("Error building session")
        raise HTTPException(500, f"Internal error: {str(e)}")


# ---------------------------------------------------------------------------
# GET /api/session/{id}
# ---------------------------------------------------------------------------
@app.get("/api/session/{session_id}", response_model=SessionStatusResponse)
def get_session(session_id: str, db: Session = Depends(get_db)):
    """Get session metadata and current status."""
    session = db.query(GameSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    return SessionStatusResponse(
        session_id=session.id,
        status=session.status,
        team_a=session.team_a,
        team_b=session.team_b,
        rating=session.rating,
        card_size=session.card_size,
        duration=session.duration,
        started_at=session.started_at,
        winner=session.winner,
    )


# ---------------------------------------------------------------------------
# GET /api/board/{id}
# ---------------------------------------------------------------------------
@app.get("/api/board/{session_id}", response_model=BoardResponse)
def get_board(session_id: str, db: Session = Depends(get_db)):
    """Get the full current board state. Called on page load and reconnect."""
    session = db.query(GameSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    cells = get_board_cells(session_id, db)
    scores = get_scores(session_id, db)

    cell_responses = [
        CellResponse(
            id=c.id, row=c.row, col=c.col,
            problem_id=c.problem_id, problem_url=c.problem_url,
            problem_name=c.problem_name, rating=c.rating,
            solved_by=c.solved_by, team=c.team,
            solved_at=c.solved_at, placed_at=c.placed_at,
            conqueror=getattr(c, "conqueror", None),
        )
        for c in cells
    ]

    return BoardResponse(
        session_id=session.id,
        status=session.status,
        started_at=session.started_at,
        duration=session.duration,
        card_size=session.card_size,
        scores=scores,
        cells=cell_responses,
    )


# ---------------------------------------------------------------------------
# POST /api/poll/{id}
# ---------------------------------------------------------------------------
@app.post("/api/poll/{session_id}", response_model=PollResponse)
def poll_session(session_id: str, db: Session = Depends(get_db)):
    """
    Trigger solve detection for all users in this session.
    Called by the frontend every 15s.
    """
    result = run_poll(session_id, db)
    return PollResponse(status=result["status"], message=result.get("message", ""))


# ---------------------------------------------------------------------------
# GET /api/result/{id}
# ---------------------------------------------------------------------------
@app.get("/api/result/{session_id}", response_model=ResultResponse)
def get_result(session_id: str, db: Session = Depends(get_db)):
    """Get final game result. Only valid when status='finished'."""
    session = db.query(GameSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    cells = get_board_cells(session_id, db)
    scores = get_scores(session_id, db)

    cell_responses = [
        CellResponse(
            id=c.id, row=c.row, col=c.col,
            problem_id=c.problem_id, problem_url=c.problem_url,
            problem_name=c.problem_name, rating=c.rating,
            solved_by=c.solved_by, team=c.team,
            solved_at=c.solved_at, placed_at=c.placed_at,
            conqueror=getattr(c, "conqueror", None),
        )
        for c in cells
    ]

    return ResultResponse(
        session_id=session.id,
        winner=session.winner,
        scores=scores,
        ended_at=session.ended_at,
        cells=cell_responses,
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"status": "ok", "timestamp": int(time.time())}
