# CP Bingo — System Architecture

## 1. Overview

CP Bingo is a real-time multiplayer bingo game built on top of the Codeforces competitive programming platform. Two teams of users race to solve Codeforces problems arranged on a bingo card. Every time a user on a team solves a problem, their cell is marked, and a new harder problem replaces it. The game ends when one team completes a bingo or the timer expires.

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                          Client (Browser)                       │
│                        React SPA (Vite)                         │
│   [Session Setup] → [Bingo Board] → [Live Updates] → [Result]  │
└───────────────┬─────────────────────────────┬───────────────────┘
                │ REST (HTTP)                 │ WebSocket (ws://)
                ▼                             ▼
┌──────────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                             │
│  ┌────────────────┐  ┌─────────────────┐  ┌──────────────────┐  │
│  │  Session API   │  │   Game Logic    │  │  WebSocket Hub   │  │
│  │  /session/*    │  │   /board/*      │  │  ws://game/{id}  │  │
│  └────────────────┘  └─────────────────┘  └──────────────────┘  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │              Poller Service (Background Task)              │  │
│  │   Polls Codeforces API every N seconds per active session  │  │
│  └────────────────────────────────────────────────────────────┘  │
└───────────────────────────┬──────────────────────────────────────┘
                            │
          ┌─────────────────┼─────────────────┐
          ▼                 ▼                 ▼
  ┌───────────────┐  ┌────────────┐  ┌───────────────┐
  │ Codeforces    │  │  SQLite    │  │  Problem Pool  │
  │    API        │  │    DB      │  │   (in-memory   │
  │ (external)    │  │            │  │   cache/set)   │
  └───────────────┘  └────────────┘  └───────────────┘
```

---

## 3. Component Breakdown

### 3.1 Frontend (React + Vite)

**Responsibilities**
- Collect usernames for Team A and Team B (multi-user per team)
- Set initial problem rating `x` and card size (e.g., 5×5)
- Display the live bingo board with problem links, status colors, and owner info
- Show team score, timer, and game result
- Connect to the WebSocket for real-time push updates

**Pages / Views**

| Route | Component | Purpose |
|---|---|---|
| `/` | `SetupPage` | Enter team usernames, rating, start game |
| `/game/:sessionId` | `GamePage` | Live bingo board + timer + scores |
| `/result/:sessionId` | `ResultPage` | Final winner, board replay, scores |

**Key React Components**

```
<App>
  <SetupPage>
    <TeamInput teamName="A" />
    <TeamInput teamName="B" />
    <RatingSlider />
    <StartButton />
  </SetupPage>

  <GamePage>
    <TimerBar />
    <ScoreBoard teamA={...} teamB={...} />
    <BingoGrid cells={cells} />   ← grid of <Cell /> components
    <WinBanner />                 ← shown when bingo is hit
  </GamePage>

  <ResultPage>
    <WinnerAnnouncement />
    <FinalBoard />
    <TeamStatsTable />
  </ResultPage>
</App>
```

**State Management** — React Context + `useReducer` for game state. WebSocket events dispatch actions that update the board in place.

---

### 3.2 Backend (FastAPI)

#### 3.2.1 REST API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/session/create` | Create a new game session |
| `GET` | `/session/{id}` | Get session metadata |
| `GET` | `/board/{id}` | Get current board state |
| `GET` | `/result/{id}` | Get final result after game ends |

#### 3.2.2 WebSocket Endpoint

```
ws://<host>/ws/game/{session_id}
```

- Clients join on game page load
- Server broadcasts `board_update` events whenever a cell is solved or a new problem is placed
- Server broadcasts `game_over` when bingo is complete or timer expires
- Server broadcasts `tick` every second to sync the timer

#### 3.2.3 Internal Services

**`SessionService`**
- Creates session with unique `session_id` (UUID)
- Stores team rosters, initial rating `x`, card size, start time, duration

**`ProblemPoolService`**
- On session create: fetches the Codeforces problem list filtered by rating `x`
- Excludes problems previously attempted by **any** user on either team (using CF submission history)
- Maintains an ordered pool of unseen problems per session

**`BoardService`**
- Generates the initial N×N grid by sampling `N²` problems from the pool
- On solve: marks the cell, replaces it with next problem from pool at rating `x + 100`
- Checks bingo condition after every update (rows, columns, diagonals)

**`PollerService`** (Background `asyncio` task per session)
- Polls `api.codeforces.com/api/user.status?handle=<user>&from=1&count=10` every **15 seconds** for each active player
- Compares submission timestamps against session start time
- On a new accepted submission that matches a board problem, triggers `BoardService.mark_solved()`

**`BroadcastService`** (WebSocket Hub)
- Manages a dict of `{session_id → [WebSocket connections]}`
- `broadcast(session_id, payload)` sends JSON to all connected clients

---

### 3.3 Database (SQLite via SQLAlchemy)

#### Tables

```sql
-- One row per game session
CREATE TABLE sessions (
    id          TEXT PRIMARY KEY,        -- UUID
    team_a      TEXT NOT NULL,           -- JSON list of CF handles
    team_b      TEXT NOT NULL,           -- JSON list of CF handles
    rating      INTEGER NOT NULL,        -- starting rating x
    card_size   INTEGER NOT NULL,        -- e.g. 5
    duration    INTEGER NOT NULL,        -- seconds
    started_at  DATETIME NOT NULL,
    ended_at    DATETIME,
    winner      TEXT,                    -- "A", "B", or "DRAW"
    status      TEXT DEFAULT 'active'    -- active | finished
);

-- One row per cell in the bingo grid
CREATE TABLE board_cells (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL REFERENCES sessions(id),
    row         INTEGER NOT NULL,
    col         INTEGER NOT NULL,
    problem_id  TEXT NOT NULL,           -- CF contest_id/index e.g. "1900A"
    problem_url TEXT NOT NULL,
    rating      INTEGER NOT NULL,
    solved_by   TEXT,                    -- CF handle who solved it
    team        TEXT,                    -- "A" or "B"
    solved_at   DATETIME,
    placed_at   DATETIME NOT NULL        -- datetime when problem was placed on cell
);

-- Track which problems have been used/seen per session
CREATE TABLE used_problems (
    session_id  TEXT NOT NULL,
    problem_id  TEXT NOT NULL,
    PRIMARY KEY (session_id, problem_id)
);

-- Cache CF submission timestamps to avoid re-processing
CREATE TABLE submission_cache (
    session_id    TEXT NOT NULL,
    handle        TEXT NOT NULL,
    submission_id INTEGER NOT NULL,
    PRIMARY KEY (session_id, handle, submission_id)
);
```

---

### 3.4 Codeforces API Integration

| API Call | Endpoint | When |
|---|---|---|
| Fetch problem list | `problemset.problems?tags=&minRating=x&maxRating=x` | Session creation |
| Fetch user submission history | `user.status?handle=<h>&from=1&count=20` | Poller (every 15s) |
| Validate usernames | `user.info?handles=<h1>;<h2>;...` | Setup form validation |

**Rate Limiting** — Codeforces enforces ~5 requests/second. The poller staggers requests across users using `asyncio.sleep()` gaps. A **TTL cache** (in-memory dict with expiry) prevents duplicate calls within 10s windows.

---

## 4. Data Flow

### 4.1 Session Creation

```
User fills SetupPage
    → POST /session/create {team_a, team_b, rating, card_size, duration}
        → Validate usernames via CF user.info
        → Fetch submission history for all users → build exclusion set
        → Fetch problems at rating x → filter exclusions → build pool
        → Sample N² problems → store board_cells
        → Spawn PollerService background task for this session
        → Return {session_id}
    → Frontend redirects to /game/{session_id}
    → Frontend opens WebSocket ws://host/ws/game/{session_id}
```

### 4.2 Live Solve Detection

```
PollerService (every 15s per user):
    → GET user.status?handle=<h>
        → Filter submissions: verdict=OK, time > session.started_at
        → For each new accepted submission:
            → Check if problem_id exists in board_cells (session)
            → If yes and cell not yet solved:
                → Mark cell solved (solved_by, team, solved_at)
                → Replace cell with next problem from pool (rating x+100)
                → Check bingo condition
                → BroadcastService.broadcast(session_id, board_update_payload)
                → If bingo → update session.winner, session.status
                           → broadcast game_over
```

### 4.3 Timer Expiry

```
PollerService also tracks elapsed time:
    → If now > started_at + duration AND session.status == 'active':
        → Tally scores (cells solved per team)
        → Set winner = team with more solves (or DRAW)
        → broadcast game_over
        → Stop poller for this session
```

---

## 5. Bingo Win Detection

After each cell update, check all **rows**, **columns**, and **2 diagonals** of the N×N grid for the current team. A line is "won" if all N cells in it are solved by the same team.

```python
def check_bingo(board: list[list[Cell]], team: str) -> bool:
    n = len(board)
    # rows
    for row in board:
        if all(c.team == team for c in row): return True
    # cols
    for col in range(n):
        if all(board[r][col].team == team for r in range(n)): return True
    # diagonals
    if all(board[i][i].team == team for i in range(n)): return True
    if all(board[i][n-1-i].team == team for i in range(n)): return True
    return False
```

---

## 6. Project Directory Structure

```
CPbingo/
├── backend/
│   ├── main.py                   # FastAPI app entry point
│   ├── database.py               # SQLAlchemy engine & session
│   ├── models.py                 # ORM models (sessions, board_cells, …)
│   ├── schemas.py                # Pydantic request/response schemas
│   ├── routers/
│   │   ├── session.py            # POST /session/create, GET /session/{id}
│   │   ├── board.py              # GET /board/{id}
│   │   └── result.py             # GET /result/{id}
│   ├── services/
│   │   ├── codeforces.py         # CF API wrapper + TTL cache
│   │   ├── problem_pool.py       # Problem filtering & pool management
│   │   ├── board_service.py      # Board generation, solve, bingo check
│   │   ├── poller.py             # Background asyncio polling loop
│   │   └── broadcast.py          # WebSocket hub
│   ├── ws/
│   │   └── game.py               # WebSocket endpoint /ws/game/{id}
│   └── requirements.txt
│
├── frontend/
│   ├── index.html
│   ├── vite.config.js
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx
│   │   ├── context/
│   │   │   └── GameContext.jsx   # Global game state (useReducer)
│   │   ├── pages/
│   │   │   ├── SetupPage.jsx
│   │   │   ├── GamePage.jsx
│   │   │   └── ResultPage.jsx
│   │   ├── components/
│   │   │   ├── BingoGrid.jsx
│   │   │   ├── Cell.jsx
│   │   │   ├── TimerBar.jsx
│   │   │   ├── ScoreBoard.jsx
│   │   │   └── WinBanner.jsx
│   │   ├── hooks/
│   │   │   └── useGameSocket.js  # WebSocket connection hook
│   │   └── api/
│   │       └── client.js         # Axios REST helpers
│   └── package.json
│
├── problemStatement.md
├── architecture.md               # ← this file
└── docker-compose.yml            # (optional) local dev orchestration
```

---

## 7. WebSocket Message Protocol

All messages are JSON.

### Server → Client

| Event | Payload | Trigger |
|---|---|---|
| `board_update` | `{cells: [...], scores: {A: n, B: n}}` | A cell is solved |
| `tick` | `{elapsed: seconds, remaining: seconds}` | Every second |
| `game_over` | `{winner: "A"\|"B"\|"DRAW", scores: {...}}` | Bingo or timer end |
| `error` | `{message: string}` | Invalid session ID |

### Client → Server

| Event | Purpose |
|---|---|
| `ping` | Keep-alive heartbeat |

---

## 8. Non-Functional Considerations

| Concern | Approach |
|---|---|
| **CF API rate limits** | Staggered async polling, per-user TTL cache (10s) |
| **Concurrent sessions** | One asyncio task per session; tasks cancelled on game end |
| **Session isolation** | All queries scoped by `session_id` |
| **Problem freshness** | Problem pool built at session start; `used_problems` prevents repeats |
| **Fairness** | Problems filtered to exclude any previously **attempted** problem by any user |
| **Scalability** | SQLite sufficient for hackathon/demo scale; can swap to PostgreSQL + Redis pub/sub for production |
| **Security** | Session IDs are UUIDs; no authentication needed for demo scope |

---

## 9. Development Setup

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev        # Vite dev server on :5173
```

CORS: FastAPI configured with `allow_origins=["http://localhost:5173"]` during development.

---

## 10. Key Dependencies

### Backend
| Package | Purpose |
|---|---|
| `fastapi` | Web framework |
| `uvicorn` | ASGI server |
| `sqlalchemy` | ORM |
| `aiosqlite` | Async SQLite driver |
| `httpx` | Async HTTP client for CF API |
| `websockets` | WebSocket support (via FastAPI) |
| `pydantic` | Schema validation |

### Frontend
| Package | Purpose |
|---|---|
| `react` + `react-dom` | UI |
| `vite` | Build tool / dev server |
| `react-router-dom` | Client-side routing |
| `axios` | REST calls |
| `zustand` (optional) | Lightweight state if Context becomes unwieldy |

---

## 11. Serverless (Vercel) Deployment Architecture Variation

To deploy the application to Vercel's serverless environment, the architecture scales down stateful services in favor of managed serverless equivalents:

* **Database (PostgreSQL / Neon):** Swapped from SQLite to serverless Neon PostgreSQL to persist state across serverless function lifecycles (which have an ephemeral filesystem).
* **Real-time Engine (Pusher Channels):** Swapped from FastAPI WebSocket server to Pusher Channels since Vercel serverless functions cannot maintain long-lived WebSocket connections.
* **Polling Loop (Client-Triggered):** The persistent server-side background poller is replaced by client-triggered intervals (`POST /api/poll/{id}`) initiated by the active frontend game client every 15 seconds.
* **Two-Phase Initialization:** To bypass Vercel's request timeout limits (10s), session creation is split into `POST /api/session/create` (instant metadata insert) followed by `POST /api/session/{id}/build` (which builds the problem pool and generates the board).
