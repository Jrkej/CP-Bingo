"""
Board Service — generates boards, marks solves, checks bingo.

This contains the core transactional logic for:
  - Generating the initial NxN bingo grid
  - Marking a cell as solved (with placed_at validation — careful.md §5.7)
  - Replacing solved cells with harder problems
  - Checking bingo conditions (rows, columns, diagonals)
  - Fetching board state and scores

Public functions:
  - generate_board(session_id, card_size, base_rating, started_at, db) → list[BoardCell]
  - mark_solved(session_id, problem_id, handle, team, submission_ts, db) → BoardCell | None
  - check_bingo(session_id, team, card_size, db) → bool
  - get_board_cells(session_id, db) → list[BoardCell]
  - get_scores(session_id, db) → dict
"""

import time
import logging
from sqlalchemy.orm import Session
from sqlalchemy import func
from api.models import BoardCell
from api.services.problem_pool import pick_next_problem, pick_replacement, PoolExhaustedError

logger = logging.getLogger(__name__)


def generate_board(
    session_id: str,
    card_size: int,
    base_rating: int,
    started_at: int,
    db: Session,
) -> list[BoardCell]:
    """
    Generate the initial NxN bingo board by picking card_size² problems
    from the pool at base_rating. Each cell gets placed_at = started_at.
    """
    cells = []
    for row in range(card_size):
        for col in range(card_size):
            problem = pick_next_problem(session_id, base_rating, db)
            if not problem:
                raise RuntimeError(
                    f"Pool exhausted while generating board at ({row},{col}). "
                    f"This should not happen — pool was validated."
                )

            cell = BoardCell(
                session_id=session_id,
                row=row,
                col=col,
                problem_id=problem.problem_id,
                problem_url=problem.problem_url,
                problem_name=problem.problem_name,
                rating=problem.rating,
                placed_at=started_at,
            )
            db.add(cell)
            cells.append(cell)

    db.flush()
    return cells


def mark_solved(
    session_id: str,
    problem_id: str,
    handle: str,
    team: str,
    submission_ts: int,
    db: Session,
) -> BoardCell | None:
    """
    Mark a cell as solved. Returns the updated cell or None if:
      - Problem is not on the board
      - Cell is already solved (double-marking prevention)
      - Submission predates cell placement (careful.md §5.7)

    Also inserts a replacement cell at the same (row, col) with a harder problem.
    All within a single DB transaction.
    """
    # Find the active (unsolved) cell with this problem
    cell = (
        db.query(BoardCell)
        .filter_by(
            session_id=session_id,
            problem_id=problem_id,
            solved_by=None,  # not yet solved
        )
        .with_for_update()
        .first()
    )

    if not cell:
        return None  # not on board or already solved

    # ⚠️ Careful.md §5.7: reject if submission predates cell placement
    if submission_ts < cell.placed_at:
        logger.info(
            f"Rejected solve for {problem_id} by {handle}: "
            f"submission_ts={submission_ts} < placed_at={cell.placed_at}"
        )
        return None

    # Check if the team is already the conqueror for this position
    # (i.e. the most recently solved cell at this row/col was by the same team)
    history = (
        db.query(BoardCell)
        .filter_by(session_id=session_id, row=cell.row, col=cell.col)
        .order_by(BoardCell.id.desc())
        .all()
    )
    current_conqueror = None
    for h_cell in history:
        if h_cell.solved_by is not None:
            current_conqueror = h_cell.team
            break
            
    if current_conqueror == team:
        logger.info(
            f"Rejected solve for {problem_id} by {handle}: "
            f"team {team} is already the conqueror at ({cell.row},{cell.col})"
        )
        return None

    # Mark the cell as solved
    cell.solved_by = handle
    cell.team = team
    cell.solved_at = submission_ts

    # Pick a replacement problem at higher rating
    try:
        replacement = pick_replacement(session_id, cell.rating, db)

        # Insert a new cell at the same grid position
        new_cell = BoardCell(
            session_id=session_id,
            row=cell.row,
            col=cell.col,
            problem_id=replacement.problem_id,
            problem_url=replacement.problem_url,
            problem_name=replacement.problem_name,
            rating=replacement.rating,
            placed_at=int(time.time()),
        )
        db.add(new_cell)

    except PoolExhaustedError:
        logger.warning(
            f"Pool exhausted for session {session_id}, "
            f"no replacement for cell ({cell.row},{cell.col})"
        )
        # Cell is solved but no replacement — game continues

    db.flush()
    return cell


def check_bingo(
    session_id: str,
    team: str,
    card_size: int,
    db: Session,
) -> bool:
    """
    Check if the given team has completed a bingo line.
    A line = all N cells in a row/column/diagonal conquered by the same team.

    We build the grid from the *most recent* cell at each (row, col) and find
    their conqueror by looking back at the solve history for each position.
    """
    # Get all cells for this session
    all_cells = (
        db.query(BoardCell)
        .filter_by(session_id=session_id)
        .order_by(BoardCell.id.desc())
        .all()
    )

    # Group cells by position to preserve history order (newest to oldest)
    pos_history: dict[tuple[int, int], list[BoardCell]] = {}
    for cell in all_cells:
        pos_history.setdefault((cell.row, cell.col), []).append(cell)

    n = card_size

    def team_at(r: int, c: int) -> str | None:
        cells = pos_history.get((r, c), [])
        for cell in cells:
            if cell.solved_by is not None:
                return cell.team
        return None

    # Check rows
    for row in range(n):
        if all(team_at(row, col) == team for col in range(n)):
            return True

    # Check columns
    for col in range(n):
        if all(team_at(row, col) == team for row in range(n)):
            return True

    # Check main diagonal
    if all(team_at(i, i) == team for i in range(n)):
        return True

    # Check anti-diagonal
    if all(team_at(i, n - 1 - i) == team for i in range(n)):
        return True

    return False


def get_board_cells(session_id: str, db: Session) -> list[BoardCell]:
    """
    Get the current board state — the most recent (active) cell
    at each (row, col) position, with the conqueror field populated.
    """
    all_cells = (
        db.query(BoardCell)
        .filter_by(session_id=session_id)
        .order_by(BoardCell.id.desc())
        .all()
    )

    # Group cells by position to find active cell and conqueror
    pos_history: dict[tuple[int, int], list[BoardCell]] = {}
    for cell in all_cells:
        pos_history.setdefault((cell.row, cell.col), []).append(cell)

    active_cells = []
    for pos, cells in pos_history.items():
        active_cell = cells[0]
        
        # Find the conqueror: team of the most recently solved cell at this position
        conqueror = None
        for cell in cells:
            if cell.solved_by is not None:
                conqueror = cell.team
                break
        
        active_cell.conqueror = conqueror
        active_cells.append(active_cell)

    return active_cells


def get_scores(session_id: str, db: Session) -> dict:
    """
    Count solved cells per team.
    Returns {"A": n, "B": m}.
    """
    rows = (
        db.query(BoardCell.team, func.count(BoardCell.id))
        .filter(
            BoardCell.session_id == session_id,
            BoardCell.solved_by.isnot(None),
        )
        .group_by(BoardCell.team)
        .all()
    )

    scores = {"A": 0, "B": 0}
    for team, count in rows:
        if team in scores:
            scores[team] = count

    return scores
