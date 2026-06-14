# CP Bingo — Implementation Plan (Vercel Deployment)

## Vercel Constraints & How We Handle Them

> [!IMPORTANT]
> Vercel runs **serverless functions** — there are no persistent processes, no native WebSocket support, and no writable filesystem. Every design decision below accounts for these limits.

| Constraint | Problem | Solution |
|---|---|---|
| No persistent background processes | Can't run asyncio polling loop | Frontend-triggered polling endpoint every 15s |
| No native WebSockets | Can't hold ws:// connections | **Pusher Channels** (free tier: 200k msg/day) |
| Ephemeral filesystem | SQLite file is lost on cold start | **Neon** (serverless PostgreSQL, free tier) |
| 10s function timeout (Hobby) | Session creation may take >10s | Two-phase init: create → async pool build |
| 250MB deployment limit | Large dependencies | Minimal dependency list, no heavy ML libs |

---

## Tech Stack (Final, Vercel-compatible)

| Layer | Technology | Reason |
|---|---|---|
| Frontend | React + Vite | Static build, served from Vercel CDN |
| Backend API | FastAPI (Python 3.11) | Vercel Python runtime via `api/index.py` |
| Database | Neon PostgreSQL | Serverless, free tier, Vercel integration |
| ORM | SQLAlchemy (sync, `psycopg2-binary`) | Simpler than async for serverless |
| Real-time Push | Pusher Channels | WebSocket abstraction, Python + JS SDKs |
| CF HTTP calls | `httpx` (sync) | Lightweight, works in serverless |
| Env management | Vercel Environment Variables | Secrets never in code |

> **Why sync SQLAlchemy + psycopg2 instead of async?**
> Vercel serverless functions are single-request; there is no event loop to benefit from async DB. Sync is simpler and avoids cold-start issues with asyncpg connection pools.

---

## Project Directory Structure

```
CPbingo/
├── api/
│   ├── index.py              # FastAPI app — all routes mounted here
│   ├── db.py                 # SQLAlchemy engine + session factory
│   ├── models.py             # ORM table definitions
│   ├── schemas.py            # Pydantic request/response models
│   ├── services/
│   │   ├── codeforces.py     # CF API wrapper + simple TTL cache
│   │   ├── problem_pool.py   # Pool build, filtering, replacement pick
│   │   ├── board_service.py  # Board generation, solve, bingo check
│   │   ├── poll_service.py   # Per-session poll logic (stateless)
│   │   └── pusher_service.py # Pusher event publisher
│   └── requirements.txt
│
├── src/                      # React frontend
│   ├── main.jsx
│   ├── App.jsx
│   ├── context/GameContext.jsx
│   ├── pages/
│   │   ├── SetupPage.jsx
│   │   ├── GamePage.jsx
│   │   └── ResultPage.jsx
│   ├── components/
│   │   ├── BingoGrid.jsx
│   │   ├── Cell.jsx
│   │   ├── TimerBar.jsx
│   │   ├── ScoreBoard.jsx
│   │   └── WinBanner.jsx
│   ├── hooks/
│   │   ├── usePusher.js      # Pusher channel subscription
│   │   └── usePoll.js        # 15s interval → POST /api/poll/{id}
│   └── api/client.js         # Axios REST helpers
│
├── vercel.json               # Routing + Python runtime config
├── vite.config.js
├── package.json
├── problemStatement.md
├── architecture.md
├── careful.md
└── implementationPlan.md     ← this file
```

---

## Database Schema (PostgreSQL / Neon)

```sql
-- Sessions table
CREATE TABLE sessions (
    id          TEXT PRIMARY KEY,          -- UUID v4
    team_a      JSONB NOT NULL,            -- ["handle1", "handle2"]
    team_b      JSONB NOT NULL,
    rating      INTEGER NOT NULL,          -- starting rating x
    card_size   INTEGER NOT NULL,          -- 3, 4, or 5
    duration    INTEGER NOT NULL,          -- seconds
    started_at  BIGINT NOT NULL,           -- Unix timestamp UTC
    ended_at    BIGINT,
    winner      TEXT,                      -- 'A', 'B', 'DRAW'
    status      TEXT DEFAULT 'initializing' -- initializing|active|finished
);

-- Board cells
CREATE TABLE board_cells (
    id          SERIAL PRIMARY KEY,
    session_id  TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    row         INTEGER NOT NULL,
    col         INTEGER NOT NULL,
    problem_id  TEXT NOT NULL,             -- e.g. "1900A"
    problem_url TEXT NOT NULL,
    problem_name TEXT NOT NULL,
    rating      INTEGER NOT NULL,
    solved_by   TEXT,                      -- CF handle
    team        TEXT,                      -- 'A' or 'B'
    solved_at   BIGINT,                    -- Unix timestamp
    placed_at   BIGINT NOT NULL            -- Unix timestamp when cell was placed ⚠️
);

-- Problem pool persisted per session (survives serverless restarts)
CREATE TABLE problem_pool (
    session_id  TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    problem_id  TEXT NOT NULL,
    problem_url TEXT NOT NULL,
    problem_name TEXT NOT NULL,
    rating      INTEGER NOT NULL,
    used        BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (session_id, problem_id)
);

-- Submission cache to avoid reprocessing
CREATE TABLE submission_cache (
    session_id    TEXT NOT NULL,
    handle        TEXT NOT NULL,
    submission_id BIGINT NOT NULL,
    PRIMARY KEY (session_id, handle, submission_id)
);

-- Indexes for hot paths
CREATE INDEX idx_board_cells_session ON board_cells(session_id);
CREATE INDEX idx_pool_session_unused ON problem_pool(session_id, used, rating);
CREATE INDEX idx_sub_cache_session_handle ON submission_cache(session_id, handle);
```

---

## REST API Endpoints (all under `/api/`)

| Method | Path | Description | Notes |
|---|---|---|---|
| `POST` | `/api/session/create` | Phase 1: validate + create session skeleton | Returns `session_id` immediately |
| `POST` | `/api/session/{id}/build` | Phase 2: fetch CF data + generate board | Called by frontend after create |
| `GET` | `/api/session/{id}` | Get session status + metadata | Used to poll init progress |
| `GET` | `/api/board/{id}` | Get full board state | Called on page load & reconnect |
| `POST` | `/api/poll/{id}` | Trigger solve detection for all users | Called by frontend every 15s |
| `GET` | `/api/result/{id}` | Get final result | After game_over |

---

## Implementation Steps

### Step 0 — Accounts & Environment Setup

**0.1 Create Accounts**
- [ ] [Neon](https://neon.tech) — create a free project, copy `DATABASE_URL` (postgres connection string)
- [ ] [Pusher](https://pusher.com) — create a Channels app, copy `PUSHER_APP_ID`, `PUSHER_KEY`, `PUSHER_SECRET`, `PUSHER_CLUSTER`
- [ ] [Vercel](https://vercel.com) — connect GitHub repo, add environment variables

**0.2 Environment Variables (set in Vercel dashboard + local `.env`)**
```
DATABASE_URL=postgres://...
PUSHER_APP_ID=...
PUSHER_KEY=...
PUSHER_SECRET=...
PUSHER_CLUSTER=ap2
VITE_PUSHER_KEY=...          # public, used by React
VITE_PUSHER_CLUSTER=ap2
VITE_API_BASE=https://your-app.vercel.app
```

**0.3 Initialize Project**
```bash
# Frontend scaffold
npm create vite@latest . -- --template react
npm install axios pusher-js react-router-dom

# Backend deps
mkdir api && cd api
pip install fastapi uvicorn sqlalchemy psycopg2-binary httpx pusher pydantic python-dotenv
pip freeze > requirements.txt
```

**0.4 `vercel.json`**
```json
{
  "builds": [
    { "src": "api/index.py", "use": "@vercel/python" },
    { "src": "package.json", "use": "@vercel/static-build",
      "config": { "distDir": "dist" } }
  ],
  "routes": [
    { "src": "/api/(.*)", "dest": "api/index.py" },
    { "src": "/(.*)", "dest": "/dist/$1" }
  ]
}
```

**0.5 `vite.config.js`** — proxy `/api` to backend in dev
```js
export default {
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' }
  }
}
```

---

### Step 1 — Database Layer (`api/db.py`, `api/models.py`)

**1.1 `api/db.py`** — engine + session factory
```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import os

DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

**1.2 `api/models.py`** — SQLAlchemy ORM models matching schema above
- `Session` model
- `BoardCell` model (include `placed_at` column — see careful.md §5.7)
- `ProblemPool` model
- `SubmissionCache` model

**1.3 Run migrations** — connect to Neon via `psql $DATABASE_URL` and execute the `CREATE TABLE` statements from the schema above.

**Verification:** Write a quick `test_db.py` that inserts a row and reads it back.

---

### Step 2 — Codeforces Service (`api/services/codeforces.py`)

**2.1 HTTP client** — use `httpx.Client()` (sync)

```python
CF_BASE = "https://codeforces.com/api"

def cf_get(endpoint: str, params: dict) -> dict:
    """Calls CF API, raises on FAILED status. Retries once on 429."""
    ...
```

**2.2 `validate_handles(handles: list[str]) -> dict`**
- Calls `user.info?handles=h1;h2;...`
- Returns dict of `{handle: canonical_handle}` or raises with per-handle errors
- Normalise handles to the casing returned by CF

**2.3 `fetch_all_submissions(handle: str, since_ts: int = 0) -> list[dict]`**
- Calls `user.status?handle=X&from=1&count=100` in a loop
- Stops when the oldest submission in the page has `creationTimeSeconds < since_ts`
- Default `since_ts=0` fetches complete history (for exclusion set building)
- Respects rate limit: sleep 0.25s between calls

**2.4 `build_exclusion_set(handles: list[str]) -> set[str]`**
- Calls `fetch_all_submissions` for each handle
- Returns set of `"{contestId}{index}"` strings (e.g., `"1900A"`)

**2.5 `fetch_problems(min_rating: int, max_rating: int) -> list[dict]`**
- Calls `problemset.problems?minRating=X&maxRating=Y`
- Returns list of `{id, name, url, rating}` dicts
- Simple in-memory TTL cache (dict + timestamp) to avoid re-fetching within 60s

**Verification:** Write `python -c "from api.services.codeforces import validate_handles; print(validate_handles(['tourist']))"` — should return canonical handle.

---

### Step 3 — Problem Pool Service (`api/services/problem_pool.py`)

**3.1 `build_pool(session_id, rating_x, exclusion_set, card_size, db) -> int`**
- Fetches problems at `rating_x`, `rating_x+100`, `rating_x+200` (three tiers pre-fetched)
- Filters out any problem in `exclusion_set`
- Validates pool has at least `card_size² * 2` problems at `rating_x`; if not, raises `PoolTooSmallError`
- Bulk-inserts into `problem_pool` table with `used=False`
- Returns count of available problems

**3.2 `pick_next_problem(session_id, rating, db) -> ProblemPool | None`**
- Selects one row from `problem_pool` where `session_id=X, used=False, rating=Y` (`LIMIT 1 FOR UPDATE SKIP LOCKED` — prevents race condition between concurrent polls)
- Marks it `used=True`
- Returns the row or `None` if pool is empty (triggers fallback to next rating tier)

**3.3 `pick_replacement(session_id, base_rating, db) -> ProblemPool`**
- Tries `pick_next_problem` at `base_rating + 100`
- Falls back to `+200`, `+300` until one succeeds
- Raises `PoolExhaustedError` if all tiers empty (should not happen in practice with a good pool)

---

### Step 4 — Board Service (`api/services/board_service.py`)

**4.1 `generate_board(session_id, card_size, base_rating, db) -> list[BoardCell]`**
- Picks `card_size²` problems from pool at `base_rating`
- Creates `BoardCell` rows with `row`, `col`, `placed_at = session.started_at`
- Bulk inserts and returns cells

**4.2 `mark_solved(session_id, problem_id, handle, team, submission_ts, db) -> BoardCell | None`**

This is the core transactional function. All inside one DB transaction:
```
BEGIN;
  SELECT cell WHERE session_id=X AND problem_id=Y AND solved_by IS NULL FOR UPDATE;
  IF NOT FOUND: ROLLBACK; return None  ← already solved or not on board
  IF submission_ts < cell.placed_at: ROLLBACK; return None  ← ⚠️ see careful.md §5.7
  UPDATE cell SET solved_by=handle, team=team, solved_at=submission_ts;
  replacement = pick_replacement(session_id, cell.rating, db);
  INSERT new BoardCell(row=cell.row, col=cell.col, problem=replacement, placed_at=NOW());
COMMIT;
```
Returns the updated cell.

**4.3 `check_bingo(session_id, team, db) -> bool`**
- Fetches all cells for session, builds N×N grid
- Checks all rows, columns, and 2 diagonals for `team`
- Returns `True` if any complete line belongs to `team`

**4.4 `get_scores(session_id, db) -> dict`**
- `SELECT team, COUNT(*) FROM board_cells WHERE solved_by IS NOT NULL GROUP BY team`
- Returns `{"A": n, "B": m}`

---

### Step 5 — Pusher Service (`api/services/pusher_service.py`)

```python
import pusher, os

_client = pusher.Pusher(
    app_id=os.environ["PUSHER_APP_ID"],
    key=os.environ["PUSHER_KEY"],
    secret=os.environ["PUSHER_SECRET"],
    cluster=os.environ["PUSHER_CLUSTER"],
    ssl=True
)

def push_board_update(session_id: str, cells: list, scores: dict):
    _client.trigger(f"game-{session_id}", "board-update", {
        "cells": cells, "scores": scores
    })

def push_game_over(session_id: str, winner: str, scores: dict):
    _client.trigger(f"game-{session_id}", "game-over", {
        "winner": winner, "scores": scores
    })
```

> **Timer:** Do NOT push tick events via Pusher (wastes message quota). The frontend computes `remaining = duration - (Date.now()/1000 - started_at)` locally from `started_at` received in the board payload.

---

### Step 6 — Poll Service (`api/services/poll_service.py`)

This is the heart of the game. Called by `POST /api/poll/{session_id}`.

```python
def run_poll(session_id: str, db: Session) -> dict:
    session = db.query(Session).filter_by(id=session_id, status='active').first()
    if not session: return {"status": "not_active"}

    # Timer expiry check
    now = int(time.time())
    if now >= session.started_at + session.duration:
        _end_game_by_timer(session, db)
        return {"status": "game_over"}

    all_handles = session.team_a + session.team_b
    for handle in all_handles:
        team = "A" if handle in session.team_a else "B"
        _process_user(session, handle, team, db)

    return {"status": "ok"}
```

**`_process_user(session, handle, team, db)`**
```python
def _process_user(session, handle, team, db):
    # Fetch recent submissions (last 20 is enough for polling)
    submissions = cf_get("user.status", {"handle": handle, "from": 1, "count": 20})
    
    for sub in submissions["result"]:
        if sub["verdict"] != "OK": continue
        if sub["creationTimeSeconds"] < session.started_at: break  # older than session
        
        sub_id = sub["id"]
        problem_id = str(sub["problem"]["contestId"]) + sub["problem"]["index"]
        
        # Skip if already processed
        if db.query(SubmissionCache).filter_by(
            session_id=session.id, handle=handle, submission_id=sub_id
        ).first():
            continue
        
        # Try to mark the cell solved (transactional, handles placed_at check)
        updated_cell = mark_solved(
            session.id, problem_id, handle, team,
            sub["creationTimeSeconds"], db
        )
        
        # Always cache the submission (even if cell not matched)
        db.add(SubmissionCache(session_id=session.id, handle=handle, submission_id=sub_id))
        db.commit()
        
        if updated_cell:
            cells = get_board_cells(session.id, db)
            scores = get_scores(session.id, db)
            
            if check_bingo(session.id, team, db):
                _end_game_by_bingo(session, team, db)
                push_game_over(session.id, team, scores)
                return  # stop processing
            
            push_board_update(session.id, cells, scores)
```

---

### Step 7 — FastAPI Routers (`api/index.py`)

Mount all routes in a single FastAPI app (Vercel calls this one handler).

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
```

**Route: `POST /api/session/create`**
- Body: `{team_a: [str], team_b: [str], rating: int, card_size: int, duration: int}`
- Validate: handles valid, same handle not on both teams, 1 ≤ card_size ≤ 5
- Insert session row with `status='initializing'`
- Return `{session_id, status: "initializing"}`

**Route: `POST /api/session/{id}/build`**
- Called by frontend immediately after create
- Fetch CF data: validate handles, build exclusion set, fetch problems
- Call `build_pool()` → `generate_board()`
- Update session `status='active'`, set `started_at=NOW()`
- Return `{status: "active", board: [...]}`

> [!WARNING]
> This endpoint may take 5–15s depending on user submission history volume and CF API response time. On Vercel Hobby (10s timeout), this could fail for users with many submissions.
>
> **Mitigation:** Limit submission history fetch to `count=500` per user (practical upper bound for exclusion). If timeout occurs, return a `504` and let the frontend retry — the session row and partial pool data persist in Neon.

**Route: `GET /api/session/{id}`**
- Returns session metadata + `status` — frontend polls this after create until status becomes `active`

**Route: `GET /api/board/{id}`**
- Returns full board: all cells with `problem_id`, `problem_url`, `problem_name`, `rating`, `solved_by`, `team`, `solved_at`, `placed_at`
- Also returns `session.started_at`, `session.duration`, `scores`

**Route: `POST /api/poll/{id}`**
- Calls `run_poll(session_id, db)`
- This is the engine — called by the frontend's 15s interval

**Route: `GET /api/result/{id}`**
- Returns `{winner, scores, ended_at, board}` — only valid when `status='finished'`

---

### Step 8 — Frontend Pages (`src/`)

**8.1 `SetupPage.jsx`**
- Form: Team A handles (comma-separated), Team B handles, rating (dropdown: 800–2000 in 100 steps), card size (3/4/5), duration (minutes dropdown)
- On Submit:
  1. `POST /api/session/create` → get `session_id`
  2. `POST /api/session/{id}/build` → wait for board
  3. Navigate to `/game/{session_id}`
- Show loading spinner during build phase with progress message

**8.2 `GamePage.jsx`**
- On mount: `GET /api/board/{id}` → render board
- Subscribe to Pusher channel `game-{session_id}`
- Listen for `board-update` → update cells + scores in Context
- Listen for `game-over` → navigate to `/result/{session_id}`
- `usePoll` hook: `setInterval(() => POST /api/poll/{id}, 15000)`
- Timer: pure client-side countdown from `started_at + duration`

**8.3 `ResultPage.jsx`**
- `GET /api/result/{id}` → display winner, final board, team stats

**8.4 `usePusher.js` hook**
```js
import Pusher from 'pusher-js'

const pusher = new Pusher(import.meta.env.VITE_PUSHER_KEY, {
  cluster: import.meta.env.VITE_PUSHER_CLUSTER
})

export function usePusherChannel(sessionId, handlers) {
  useEffect(() => {
    const channel = pusher.subscribe(`game-${sessionId}`)
    Object.entries(handlers).forEach(([event, fn]) => channel.bind(event, fn))
    return () => pusher.unsubscribe(`game-${sessionId}`)
  }, [sessionId])
}
```

**8.5 `usePoll.js` hook**
```js
export function usePoll(sessionId, intervalMs = 15000) {
  useEffect(() => {
    const id = setInterval(() => {
      axios.post(`/api/poll/${sessionId}`).catch(console.warn)
    }, intervalMs)
    return () => clearInterval(id)
  }, [sessionId])
}
```

---

### Step 9 — Local Development & Testing

**Run backend locally:**
```bash
cd api
uvicorn index:app --reload --port 8000
```

**Run frontend locally:**
```bash
npm run dev   # Vite on :5173, proxies /api to :8000
```

**Manual test checklist:**
- [ ] Create session with 2 known CF handles per team
- [ ] Verify board cells are correct rating and not previously attempted
- [ ] Solve a problem on CF → wait for next poll → verify cell is marked
- [ ] Verify replacement cell appears with higher rating
- [ ] Solve a replacement problem before it appears → verify it is NOT auto-credited (§5.7 check)
- [ ] Verify Pusher event fires and React board updates in real time
- [ ] Complete a bingo line → verify `game_over` is pushed and result page loads
- [ ] Let timer expire → verify winner by score count

---

### Step 10 — Vercel Deployment

**10.1 Push to GitHub**
```bash
git init && git add . && git commit -m "initial"
git remote add origin https://github.com/you/CPbingo.git
git push -u origin main
```

**10.2 Import in Vercel**
- Import repo → Framework preset: **Vite**
- Build command: `npm run build`
- Output directory: `dist`
- Add all environment variables from Step 0.2

**10.3 Post-deploy checks**
- [ ] `GET https://your-app.vercel.app/api/session/nonexistent` returns 404 (API is live)
- [ ] Frontend loads at root URL
- [ ] Create a game session end-to-end in production

---

## Implementation Order Summary

```
Step 0  → Accounts + project init + vercel.json
Step 1  → DB schema + models (foundation for everything)
Step 2  → CF API wrapper + test fetching (validate early)
Step 3  → Problem pool service (depends on CF + DB)
Step 4  → Board service (depends on pool)
Step 5  → Pusher service (independent)
Step 6  → Poll service (depends on CF + board + pusher)
Step 7  → FastAPI routes (wires all services together)
Step 8  → React frontend (depends on API being functional)
Step 9  → Local E2E testing
Step 10 → Deploy to Vercel
```

---

## Key Dependencies (`api/requirements.txt`)

```
fastapi==0.111.0
uvicorn==0.29.0
sqlalchemy==2.0.30
psycopg2-binary==2.9.9
httpx==0.27.0
pusher==3.3.2
pydantic==2.7.1
python-dotenv==1.0.1
```

## Key Dependencies (`package.json`)

```json
{
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.23.1",
    "axios": "^1.7.2",
    "pusher-js": "^8.4.0"
  },
  "devDependencies": {
    "vite": "^5.2.0",
    "@vitejs/plugin-react": "^4.3.0"
  }
}
```

---

## Cross-References

| Topic | Document |
|---|---|
| Full system design | `architecture.md` |
| Edge cases & gotchas | `careful.md` (especially §1.1, §2.2, §5.7) |
| Problem statement | `problemStatement.md` |
