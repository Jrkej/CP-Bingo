<p align="center">
  <img src="https://img.shields.io/badge/CP-Bingo-6366f1?style=for-the-badge&labelColor=0a0e1a&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9IiM2MzY2ZjEiIHN0cm9rZS13aWR0aD0iMiI+PHJlY3QgeD0iMyIgeT0iMyIgd2lkdGg9IjE4IiBoZWlnaHQ9IjE4IiByeD0iMiIvPjxsaW5lIHgxPSIzIiB5MT0iOSIgeDI9IjIxIiB5Mj0iOSIvPjxsaW5lIHgxPSIzIiB5MT0iMTUiIHgyPSIyMSIgeTI9IjE1Ii8+PGxpbmUgeDE9IjkiIHkxPSIzIiB4Mj0iOSIgeTI9IjIxIi8+PGxpbmUgeDE9IjE1IiB5MT0iMyIgeDI9IjE1IiB5Mj0iMjEiLz48L3N2Zz4=" alt="CP Bingo" />
</p>

<h1 align="center">CP Bingo</h1>

<p align="center">
  <b>A real-time competitive programming bingo game powered by Codeforces.</b><br/>
  Two teams. One bingo card. Race to solve problems and complete a line first.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/React-61DAFB?style=flat-square&logo=react&logoColor=black" />
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white" />
  <img src="https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white" />
  <img src="https://img.shields.io/badge/Vercel-000000?style=flat-square&logo=vercel&logoColor=white" />
  <img src="https://img.shields.io/badge/Pusher-300D4F?style=flat-square&logo=pusher&logoColor=white" />
</p>

---

## 🎮 What is CP Bingo?

CP Bingo turns competitive programming into a team sport. Two teams compete on a shared bingo card filled with Codeforces problems. When a player solves a problem on Codeforces, their team claims that cell — and a harder replacement problem takes its place. First team to complete a full row, column, or diagonal wins!

### ✨ Key Features

- **Team-based gameplay** — 2 teams with multiple Codeforces users each
- **Dynamic bingo card** — NxN grid (3×3, 4×4, or 5×5) of CF problems
- **Live solve detection** — polls Codeforces submissions every 15 seconds
- **Escalating difficulty** — solved cells are replaced with problems rated +100 higher
- **Real-time updates** — all players see board changes instantly via Pusher
- **Fair problem selection** — only problems unattempted by any player are used
- **Configurable** — choose starting rating (800–3500), card size, and game duration
- **Session-based** — each game has a unique shareable URL
- **Timer** — games end on bingo or when the countdown expires (winner by score)

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    React SPA (Vite)                           │
│   SetupPage  →  GamePage (live board)  →  ResultPage         │
└──────────┬──────────────────────────────────┬────────────────┘
           │ REST API                         │ Pusher (real-time)
           ▼                                  ▼
┌──────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                            │
│   Session API  │  Board API  │  Poll Engine  │  Pusher Hub   │
└──────────────────────────┬───────────────────────────────────┘
                           │
            ┌──────────────┼──────────────┐
            ▼              ▼              ▼
     Neon PostgreSQL   Codeforces API   Pusher Channels
```

> **Serverless-first** — designed to deploy on Vercel with zero persistent processes. The poll engine runs client-triggered (every 15s), the DB is serverless Neon Postgres, and real-time push uses Pusher Channels.

---

## 📁 Project Structure

```
CPbingo/
│
├── api/                              # ── Python Backend (FastAPI) ──
│   ├── index.py                      # App entry — all REST routes
│   ├── db.py                         # SQLAlchemy engine + session factory
│   ├── models.py                     # ORM models (Session, BoardCell, Pool, Cache)
│   ├── schemas.py                    # Pydantic request/response schemas
│   ├── requirements.txt              # Python dependencies
│   └── services/                     # ── Independent Service Modules ──
│       ├── codeforces.py             #   CF API wrapper + rate limiting + TTL cache
│       ├── problem_pool.py           #   Problem pool build, filter, pick (DB-persisted)
│       ├── board_service.py          #   Board gen, solve marking, bingo check
│       ├── poll_service.py           #   Game engine — processes CF submissions
│       └── pusher_service.py         #   Pusher event publisher
│
├── src/                              # ── React Frontend ──
│   ├── main.jsx                      # App entry + BrowserRouter
│   ├── App.jsx                       # Route definitions
│   ├── index.css                     # Design system (dark mode, glassmorphism)
│   ├── api/
│   │   └── client.js                 # Axios REST helpers
│   ├── context/
│   │   └── GameContext.jsx           # Global state (useReducer)
│   ├── hooks/
│   │   ├── usePusher.js              # Pusher channel subscription
│   │   └── usePoll.js                # 15s poll interval trigger
│   ├── pages/
│   │   ├── SetupPage.jsx             # Team input, rating, card size, duration
│   │   ├── GamePage.jsx              # Live bingo board + timer + scores
│   │   └── ResultPage.jsx            # Winner, final board, stats
│   └── components/
│       ├── BingoGrid.jsx             # NxN grid renderer
│       ├── Cell.jsx                  # Single cell (team colour, problem link)
│       ├── TimerBar.jsx              # Countdown timer bar
│       ├── ScoreBoard.jsx            # Team A vs Team B scores
│       └── WinBanner.jsx             # Game-over overlay
│
├── index.html                        # HTML entry point
├── package.json                      # Node dependencies
├── vite.config.js                    # Vite config + dev proxy
├── vercel.json                       # Vercel build + routing config
├── .env.example                      # Environment variable template
├── .gitignore
│
├── problemStatement.md               # Original problem specification
├── architecture.md                   # Full system architecture document
├── careful.md                        # Edge cases & gotchas checklist
└── implementationPlan.md             # Step-by-step build guide
```

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.11+**
- **Node.js 18+**
- **Neon account** (free) — [neon.tech](https://neon.tech) for PostgreSQL
- **Pusher account** (free) — [pusher.com](https://pusher.com) for real-time events

### 1. Clone & Install

```bash
git clone https://github.com/jrke/CPbingo.git
cd CPbingo

# Frontend
npm install

# Backend
pip install -r api/requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Fill in your `.env`:

```env
# Neon PostgreSQL connection string
DATABASE_URL=postgres://user:password@ep-xxx.region.aws.neon.tech/dbname

# Pusher (server-side)
PUSHER_APP_ID=123456
PUSHER_KEY=your_key
PUSHER_SECRET=your_secret
PUSHER_CLUSTER=ap2

# Pusher (client-side — safe to expose)
VITE_PUSHER_KEY=your_key
VITE_PUSHER_CLUSTER=ap2

# Leave empty for local dev (Vite proxy handles it)
VITE_API_BASE=
```

### 3. Run Locally

**Terminal 1 — Backend:**
```bash
uvicorn api.index:app --reload --port 8000
```

**Terminal 2 — Frontend:**
```bash
npm run dev
```

Open **http://localhost:5173** — you're live! 🎉

---

## 🌐 Deploy to Vercel

```bash
# Push to GitHub
git add . && git commit -m "initial commit"
git push origin main
```

1. Import your repo on [vercel.com](https://vercel.com)
2. Framework preset: **Vite**
3. Build command: `npm run build`
4. Output directory: `dist`
5. Add all environment variables from `.env.example`
6. Deploy! ✅

---

## 🔌 API Reference

All endpoints are prefixed with `/api`.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/session/create` | Create a new game session (Phase 1) |
| `POST` | `/api/session/{id}/build` | Build problem pool + generate board (Phase 2) |
| `GET` | `/api/session/{id}` | Get session metadata + status |
| `GET` | `/api/board/{id}` | Get full current board state |
| `POST` | `/api/poll/{id}` | Trigger solve detection for all players |
| `GET` | `/api/result/{id}` | Get final game result |
| `GET` | `/api/health` | Health check |
| `GET` | `/api/docs` | Interactive Swagger UI |

### Session Create — Request Body

```json
{
  "team_a": ["tourist", "jiangly"],
  "team_b": ["Um_nik", "Benq"],
  "rating": 1200,
  "card_size": 5,
  "duration": 1800
}
```

---

## 🧠 How It Works

### Game Flow

```
1. SETUP       → Enter team handles, pick rating/size/duration
2. BUILD       → Backend validates handles, fetches CF history,
                  builds exclusion set, generates problem pool,
                  creates NxN board
3. PLAY        → Frontend polls /api/poll every 15s
               → Backend checks CF for new AC submissions
               → On solve: mark cell → insert replacement (rating +100)
               → Push board update to all clients via Pusher
4. END         → Bingo line completed OR timer expires
               → Winner = bingo team, or team with most solves on timer expiry
5. RESULT      → Final board, scores, winner displayed
```

### Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Client-triggered polling** | Vercel can't run background tasks; 15s interval from the browser is equivalent |
| **Pusher over WebSockets** | Serverless functions can't hold long-lived connections |
| **Neon PostgreSQL over SQLite** | Vercel's filesystem is ephemeral; Neon is serverless-native |
| **`placed_at` per cell** | Prevents crediting solves that happened before a replacement appeared (see [careful.md](careful.md) §5.7) |
| **`FOR UPDATE SKIP LOCKED`** | Prevents concurrent polls from picking the same pool problem |
| **Two-phase session init** | Avoids Vercel's 10s timeout by splitting create + build |

---

## ⚠️ Important Edge Cases

The [careful.md](careful.md) document covers 30+ edge cases. Here are the critical ones:

| Edge Case | How It's Handled |
|-----------|-----------------|
| Problem solved before it appeared on board | `placed_at` timestamp check rejects the solve |
| Same problem solved by both teams | First AC by `creationTimeSeconds` wins the cell |
| CF API rate limit (5 req/s) | Staggered requests with 300ms gaps + exponential backoff |
| Server/serverless restart | Board state is fully in DB; pool is DB-persisted |
| Double-marking a cell | `solved_by IS NULL` check inside `FOR UPDATE` lock |
| Pool exhaustion | Multi-tier fallback: rating +100 → +200 → +300 |
| User on both teams | Rejected at session creation with validation error |

---

## 🛠️ Tech Stack

### Backend
| Package | Version | Purpose |
|---------|---------|---------|
| FastAPI | 0.111.0 | REST framework |
| SQLAlchemy | 2.0.30 | ORM |
| psycopg2-binary | 2.9.9 | PostgreSQL driver |
| httpx | 0.27.0 | HTTP client for CF API |
| Pusher | 3.3.2 | Real-time event publishing |
| Pydantic | 2.7.1 | Schema validation |
| uvicorn | 0.29.0 | ASGI dev server |

### Frontend
| Package | Version | Purpose |
|---------|---------|---------|
| React | 18.3.x | UI framework |
| React Router | 6.23.x | Client-side routing |
| Axios | 1.7.x | REST client |
| Pusher.js | 8.4.x | Real-time event subscription |
| Vite | 5.2.x | Build tool + dev server |

---

## 📖 Documentation

| Document | Contents |
|----------|----------|
| [problemStatement.md](problemStatement.md) | Original feature requirements |
| [architecture.md](architecture.md) | Full system architecture with diagrams, schemas, and data flows |
| [careful.md](careful.md) | 30+ edge cases, gotchas, and a pre-launch checklist |
| [implementationPlan.md](implementationPlan.md) | Step-by-step build guide with code outlines |

---

## 🗄️ Database Schema

Four tables power the game:

| Table | Purpose |
|-------|---------|
| `sessions` | Game metadata (teams, rating, timer, status, winner) |
| `board_cells` | Every cell ever placed on the board (current + historical) |
| `problem_pool` | Pre-fetched problems per session (persists across serverless restarts) |
| `submission_cache` | Tracks processed CF submission IDs to prevent double-processing |

> Full schema with indexes: see [implementationPlan.md](implementationPlan.md#database-schema-postgresql--neon)

---

## 🤝 Contributing

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/amazing-thing`)
3. Commit your changes (`git commit -m 'Add amazing thing'`)
4. Push to the branch (`git push origin feature/amazing-thing`)
5. Open a Pull Request

---

## 📄 License

This project is open source and available under the [MIT License](LICENSE).

---

<p align="center">
  Built with 🍫 hot chocolate and competitive spirit by <b>Akshat Srivastava</b> (<a href="https://github.com/jrkej">@jrkej</a>)
</p>
