# CP Bingo — Things to Be Careful About

A living checklist of every subtle, non-obvious, or error-prone detail in the implementation. Each item explains **what** can go wrong and **how** to handle it correctly.

---

## 1. Problem Eligibility & Filtering

### 1.1 Previously Attempted Problems Must Be Excluded
> **Rule:** A problem must **not** have been attempted (AC _or_ WA/TLE/etc.) by **any** user on **either** team.

- Fetch **complete** submission history for every user before generating the board — not just recent pages.
  - CF `user.status` is paginated (`from`, `count`). Loop until you have all submissions or until submission timestamps fall before a safe cutoff (e.g., account creation date).
  - Do **not** rely only on the first page (default 10–20 results).
- Build an **exclusion set** = union of all `{contestId}{index}` problem IDs seen in any submission of any user.
- Apply this exclusion set both when:
  1. Generating the initial board.
  2. Picking replacement problems after a cell is solved.
- **Edge case:** A user may have attempted a problem under a different contest (e.g., same problem reused in Gym or Educational round). Match by `(contestId, index)` pair, not by problem name.

### 1.2 Problem Pool Must Be Large Enough
- After exclusion filtering, verify the pool has at least `N² * 2` problems remaining (buffer for replacements).
- If the pool is too small, either:
  - Widen the rating band by ±50 and try again, or
  - Surface a clear error to the user during session creation — not silently fail mid-game.

### 1.3 Do Not Reuse Problems Within a Session
- Track all problems ever placed on the board in `used_problems` table.
- When picking a replacement, skip any problem already in `used_problems` for that session — even if it was on the board and then replaced (i.e., a problem appears on the board at most once, ever).

### 1.4 Rating of Replacement Problems
- Replacement problems should be drawn at rating `x + 100` (as specified), **not** from the original `x` pool.
- Maintain a **separate pool** for each rating tier, pre-fetched and filtered at session start.
- If the `x + 100` pool is exhausted mid-game, fall back to `x + 200`, and so on — never leave an empty cell.

---

## 2. Bingo Card Correctness

### 2.1 Board State Must Be Authoritative in the Database
- The **only** source of truth for board state is `board_cells` in SQLite.
- Never rely on in-memory board representation across restarts. On every page load, the frontend must fetch the full board via `GET /board/{session_id}`.
- The poller must read from and write to the DB atomically — use a DB transaction when marking a cell solved and inserting the replacement.

### 2.2 Atomic Cell Update
When a solve is detected:
1. `BEGIN TRANSACTION`
2. Mark `board_cells` row: set `solved_by`, `team`, `solved_at`.
3. Pick next problem from pool (not already in `used_problems`).
4. Insert new replacement into `board_cells` (same row/col, new problem).
5. Insert problem ID into `used_problems`.
6. `COMMIT`

If the transaction fails, roll back entirely — never leave a cell in a half-solved state.

### 2.3 No Double-Marking
- Before marking a cell as solved, check `solved_by IS NULL` inside the same transaction.
- A race condition can occur if two pollers (or two users submitting at the same millisecond) both detect the same solve. Use a `SELECT ... FOR UPDATE` equivalent or SQLite's serialised writes to prevent double-marking.

### 2.4 Bingo Check Must Happen After Every Cell Update
- Check all rows, columns, and both diagonals after **each** cell mark.
- Track **per-team** bingo: a line counts as bingo only if all cells in it are solved by the **same team**.
- A cell solved by Team A cannot contribute to Team B's bingo line, even if it's in the same row.
- Handle simultaneous bingo (both teams complete a line in the same poll cycle) — declare a `DRAW` or give priority to the team whose solve was timestamped earlier.

### 2.5 Board Persistence Across Browser Refresh
- On reconnect, the frontend fetches `GET /board/{session_id}` to restore full state.
- The WebSocket sends the **full** board payload on connect (not just diffs), so a fresh client catches up immediately.
- `session_id` must be stored in the URL (e.g., `/game/{session_id}`) so the user can share/bookmark the game.

### 2.6 Card Size Validation
- Validate `card_size` server-side (e.g., only allow 3, 4, or 5).
- Reject values that would require more problems than are available after filtering.

---

## 3. Codeforces API Reliability

### 3.1 Rate Limiting
- CF enforces ~**5 requests/second** globally per IP.
- With many users and frequent polling, you can easily exceed this.
- Stagger requests: `await asyncio.sleep(0.25)` between each user's `user.status` call.
- Back off exponentially on HTTP 429 responses (CF returns 429 or a JSON `{"status": "FAILED"}` with comment `"Call limit exceeded"`).

### 3.2 CF API Failures Must Not Crash the Poller
- Wrap every CF API call in try/except.
- On failure, log the error and **skip** that poll cycle for that user — do not crash the entire poller task.
- If CF is down for extended time, the game continues (timer still ticks) but no solves are detected until the API recovers.

### 3.3 Username Validation at Setup
- Call `user.info?handles=...` at session creation for all usernames simultaneously.
- If **any** handle is invalid, reject the entire session creation request with a clear per-handle error message.
- Handles are **case-insensitive** on Codeforces but normalise them to their canonical form returned by the API.

### 3.4 Submission Timestamp Accuracy
- Only count submissions where `creationTimeSeconds > session.started_at` (Unix timestamp).
- Codeforces timestamps are in **UTC**. Ensure your server's `started_at` is also stored in UTC.
- A submission that was AC'd one second before the session started must **not** mark a cell.

### 3.5 Duplicate Submission Detection
- Track `submission_id` in `submission_cache` per session/user.
- On each poll, only process submission IDs not already in the cache.
- This prevents the same solve from being processed twice across poll cycles.

---

## 4. WebSocket & Real-Time Reliability

### 4.1 Client Reconnection
- Frontend must implement auto-reconnect with exponential backoff (e.g., 1s, 2s, 4s, max 30s).
- On reconnect, send a `GET /board/{session_id}` to sync any missed updates.
- WebSocket should not be the only source of state — REST is the fallback.

### 4.2 Stale WebSocket Connections
- Remove disconnected sockets from the hub immediately (catch `WebSocketDisconnect`).
- Do not broadcast to a dead connection — iterate a copy of the connections list and remove failures.

### 4.3 Timer Sync
- The canonical timer is **server-side** (based on `started_at` + `duration`).
- The frontend displays `remaining = duration - (server_now - started_at)`, received via `tick` events.
- Do not trust the browser's `Date.now()` as the sole timer — it drifts and can be manipulated.
- On reconnect, the client recalculates `remaining` from the full board payload's `started_at`.

### 4.4 Game Over Must Be Idempotent
- `game_over` may be broadcast more than once (e.g., bingo + timer expiry coincide).
- Frontend must handle duplicate `game_over` events gracefully (ignore if already in result state).
- Set `session.status = 'finished'` in the DB before broadcasting, so the poller stops on its next iteration.

---

## 5. Game Logic Edge Cases

### 5.1 Timer Expiry Scoring
- If the timer runs out, the winner is the team with the **most solved cells**.
- In case of a tie in solved cells, declare `DRAW`.
- Count only cells with `solved_at IS NOT NULL` (i.e., don't count unsolved cells toward either team).

### 5.2 A User Solves a Problem That Is No Longer on the Board
- If a user solves problem X but X was already replaced on the board (because a teammate solved it earlier), the new solve must be **ignored** — do not mark the replacement cell.
- Only accept a solve if: the problem ID exactly matches a currently-active, unsolved cell on the board.

### 5.3 Same Problem Solved by Both Teams
- Only the **first** team to have a submission accepted (by `creationTimeSeconds`) wins the cell.
- If two users from different teams submit AC at the same second, the team with the lower `submissionId` (earlier in CF's queue) wins.

### 5.4 A User Joins Both Teams
- Validate at session creation: the same CF handle must **not** appear in both Team A and Team B rosters.

### 5.5 Empty Teams
- Require at least **1 user per team** at session creation.

### 5.6 Poller Lifecycle
- The poller task for a session must be **cancelled and cleaned up** when:
  - The game ends (bingo or timer expiry), or
  - The server restarts (handle orphaned tasks on startup by checking `sessions WHERE status = 'active'` and restarting their pollers).

### 5.7 ⚠️ Conquering a Replacement Problem Solved Before It Appeared on the Board

This is the most subtle timing bug in the game.

**Scenario:**
1. Session starts at time `T0`.
2. At `T1` (T0 < T1), a user solves problem Y — but Y is sitting in the pool, not yet on the board.
3. At `T2` (T1 < T2), Team A conquers a cell → problem Y is chosen as the replacement and placed on the board with `placed_at = T2`.
4. The poller runs and finds the AC submission for Y with `creationTimeSeconds = T1`.
5. **Wrong behaviour:** The poller credits the cell as solved because `T1 > T0` (after session start).
6. **Correct behaviour:** The solve must be **rejected** because `T1 < T2` (the submission predates the cell's placement).

**Fix:**
- Add a `placed_at` column (Unix timestamp) to `board_cells`. Set it for **every** row — including the initial board cells at `session.started_at`, and replacement cells at the moment they are inserted.
- The poller's acceptance condition becomes:
  ```
  submission.creationTimeSeconds >= cell.placed_at
  ```
  not just `>= session.started_at`.
- This also correctly handles the initial board: a user who solved an initial-board problem before the session started is already excluded by the `user.status` exclusion set at setup time; but a user who solves an initial-board problem in the window between session creation and the first poll should still be credited (since `placed_at == started_at`).

**DB schema addition:**
```sql
ALTER TABLE board_cells ADD COLUMN placed_at INTEGER NOT NULL DEFAULT 0;
-- Set to session.started_at for initial cells; set to NOW() when inserting replacements.
```

**What this prevents:**
- A player from gaming the system by solving all pool problems before they appear on the board and getting instant auto-credit for every replacement cell.
- Phantom solves where the submission happened mid-game but before the specific problem was live on the board.

---

## 6. Persistence & Recovery

### 6.1 Server Restart Recovery
- On startup, query all sessions with `status = 'active'`.
- For each, restart the poller task.
- This ensures in-progress games survive server crashes/restarts.

### 6.2 Problem Pool Persistence
- The in-memory problem pool is lost on restart.
- Persist the pool in the DB (a `problem_pool` table with `session_id`, `problem_id`, `rating`, `used` flag) so the poller can replenish it after a restart.

### 6.3 Do Not Regenerate the Board on Restart
- Never regenerate the board from scratch after a restart — always read it from `board_cells`.
- Regeneration would produce a different board and corrupt the game state.

---

## 7. Frontend Gotchas

### 7.1 Optimistic UI Must Not Diverge from Server State
- Do not mark a cell as solved on the frontend until the WebSocket `board_update` confirms it.
- Avoid optimistic updates for bingo — always wait for `game_over` from the server.

### 7.2 Problem Links Must Open in a New Tab
- All problem links (`problem_url`) must use `target="_blank" rel="noopener noreferrer"`.

### 7.3 Handle Missing Session ID
- If a user navigates directly to `/game/bad-id`, the backend returns 404 — the frontend must show a user-friendly error, not a blank page.

### 7.4 Board Must Show Which Team Solved Each Cell
- Each solved cell must visually distinguish Team A vs Team B colour — not just "solved".
- Show the CF handle of the solver as a tooltip or subtitle.

---

## 8. Security & Abuse

### 8.1 Session ID Guessing
- Use UUID v4 for session IDs — not sequential integers.

### 8.2 Input Sanitisation
- Sanitise all CF handles before embedding in API URLs — reject handles containing characters outside `[a-zA-Z0-9_.-]` (CF's allowed set).
- Enforce a max of e.g. 10 users per team server-side.

### 8.3 API Key / No Auth
- CF's public API does not require a key for `user.status` and `problemset.problems`.
- If you add a CF API key for higher rate limits, **never expose it to the frontend**.

---

## 9. Quick Checklist Before Going Live

- [ ] Submission history fetched completely (all pages, not just first 20)
- [ ] Exclusion set applied for all users on both teams
- [ ] `used_problems` table prevents any problem appearing twice
- [ ] Replacement pool pre-fetched and filtered at session start
- [ ] Cell updates are transactional (no partial state)
- [ ] Double-marking prevented (check `solved_by IS NULL` in same transaction)
- [ ] Bingo checked for both teams after every update
- [ ] `game_over` sets `status = 'finished'` before broadcast
- [ ] Poller staggered to respect CF rate limits
- [ ] Poller skips gracefully on CF API errors
- [ ] Submission timestamps compared in UTC
- [ ] `submission_cache` prevents reprocessing same submission
- [ ] WebSocket sends full board snapshot on connect/reconnect
- [ ] Server restart recovers active sessions and restarts pollers
- [ ] Problem pool persisted in DB, not only in memory
- [ ] Timer is server-authoritative
- [ ] Same handle cannot be on both teams
- [ ] At least 1 user required per team
- [ ] **`board_cells.placed_at` set correctly** — initial cells get `session.started_at`; replacement cells get insertion timestamp
- [ ] **Poller validates `submission.creationTimeSeconds >= cell.placed_at`** (not just `>= session.started_at`) to prevent crediting solves on problems solved before they appeared on the board
