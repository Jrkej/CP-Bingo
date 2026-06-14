"""
Poll Service — the heart of the game engine.

Called by POST /api/poll/{session_id}. This is stateless — all state
lives in the database and Codeforces API.

Flow:
  1. Check timer expiry → end game if expired
  2. For each user in both teams:
     a. Fetch recent CF submissions
     b. For each new AC submission matching a board cell:
        - Mark cell solved (with placed_at validation)
        - Insert replacement cell
        - Check bingo → end game if bingo
        - Push board update via Pusher
"""

import time
import logging
from sqlalchemy.orm import Session as DBSession
from api.models import GameSession, SubmissionCache
from api.services.codeforces import cf_get, CodeforcesAPIError
from api.services.board_service import (
    mark_solved, check_bingo, get_board_cells, get_scores,
)
from api.services.pusher_service import push_board_update, push_game_over

logger = logging.getLogger(__name__)


def run_poll(session_id: str, db: DBSession) -> dict:
    """
    Main poll entry point. Returns a status dict.
    """
    session = (
        db.query(GameSession)
        .filter_by(id=session_id, status="active")
        .first()
    )

    if not session:
        return {"status": "not_active", "message": "Session not active or not found"}

    # Timer expiry check
    now = int(time.time())
    if now >= session.started_at + session.duration:
        return _end_game_by_timer(session, db)

    # Process each user
    all_handles = list(session.team_a) + list(session.team_b)
    team_a_set = set(h.lower() for h in session.team_a)

    for handle in all_handles:
        team = "A" if handle.lower() in team_a_set else "B"
        try:
            _process_user(session, handle, team, db)
        except Exception as e:
            logger.error(f"Error processing user {handle}: {e}")
            # Continue with other users — don't crash the whole poll

        # Re-check session status after each user (might have ended via bingo)
        db.refresh(session)
        if session.status != "active":
            return {"status": "game_over", "message": "Game ended during poll"}

    return {"status": "ok", "message": "Poll completed"}


def _process_user(
    session: GameSession,
    handle: str,
    team: str,
    db: DBSession,
):
    """Fetch recent submissions for a user and process any new solves."""
    try:
        data = cf_get("user.status", {"handle": handle, "from": 1, "count": 20})
    except CodeforcesAPIError as e:
        logger.warning(f"CF API error for {handle}: {e}")
        return

    submissions = data.get("result", [])

    for sub in submissions:
        # Only process accepted submissions
        if sub.get("verdict") != "OK":
            continue

        sub_ts = sub.get("creationTimeSeconds", 0)

        # Skip submissions older than session start
        if sub_ts < session.started_at:
            break  # sorted newest-first, so all remaining are older

        sub_id = sub.get("id")
        problem = sub.get("problem", {})
        contest_id = problem.get("contestId")
        index = problem.get("index", "")

        if not contest_id or not sub_id:
            continue

        problem_id = f"{contest_id}{index}"

        # Skip if already processed (submission_cache)
        existing = (
            db.query(SubmissionCache)
            .filter_by(
                session_id=session.id,
                handle=handle,
                submission_id=sub_id,
            )
            .first()
        )
        if existing:
            continue

        # Try to mark the cell solved
        updated_cell = mark_solved(
            session.id, problem_id, handle, team, sub_ts, db
        )

        # Always cache the submission ID (even if it didn't match a cell)
        db.add(SubmissionCache(
            session_id=session.id,
            handle=handle,
            submission_id=sub_id,
        ))
        db.commit()

        if updated_cell:
            # Fetch updated board state and push to clients
            cells = get_board_cells(session.id, db)
            scores = get_scores(session.id, db)

            cells_data = [_cell_to_dict(c) for c in cells]

            # Check bingo for the team that just solved
            if check_bingo(session.id, team, session.card_size, db):
                _end_game_by_bingo(session, team, db)
                push_game_over(session.id, team, scores)
                return  # stop processing — game is over

            push_board_update(session.id, cells_data, scores)


def _end_game_by_timer(session: GameSession, db: DBSession) -> dict:
    """End the game because the timer expired."""
    scores = get_scores(session.id, db)

    if scores["A"] > scores["B"]:
        winner = "A"
    elif scores["B"] > scores["A"]:
        winner = "B"
    else:
        winner = "DRAW"

    session.status = "finished"
    session.ended_at = int(time.time())
    session.winner = winner
    db.commit()

    push_game_over(session.id, winner, scores)

    logger.info(f"Session {session.id} ended by timer. Winner: {winner}")
    return {"status": "game_over", "message": f"Timer expired. Winner: {winner}"}


def _end_game_by_bingo(session: GameSession, team: str, db: DBSession):
    """End the game because a team completed a bingo line."""
    session.status = "finished"
    session.ended_at = int(time.time())
    session.winner = team
    db.commit()

    logger.info(f"Session {session.id} ended by bingo! Winner: Team {team}")


def _cell_to_dict(cell) -> dict:
    """Serialise a BoardCell to a dict for Pusher payload."""
    return {
        "id": cell.id,
        "row": cell.row,
        "col": cell.col,
        "problem_id": cell.problem_id,
        "problem_url": cell.problem_url,
        "problem_name": cell.problem_name,
        "rating": cell.rating,
        "solved_by": cell.solved_by,
        "team": cell.team,
        "solved_at": cell.solved_at,
        "placed_at": cell.placed_at,
        "conqueror": getattr(cell, "conqueror", None),
    }
