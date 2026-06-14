"""
Problem Pool Service — builds, stores, and picks problems from the pool.

The pool is persisted in the `problem_pool` DB table so it survives
serverless cold starts. Each session gets its own pre-filtered pool
at multiple rating tiers (x, x+100, x+200).

Public functions:
  - build_pool(session_id, rating_x, exclusion_set, card_size, db) → int
  - pick_next_problem(session_id, rating, db) → ProblemPool | None
  - pick_replacement(session_id, base_rating, db) → ProblemPool
"""

import logging
from sqlalchemy.orm import Session
from api.models import ProblemPool
from api.services.codeforces import fetch_problems

logger = logging.getLogger(__name__)


class PoolTooSmallError(Exception):
    """Not enough eligible problems at the requested rating."""
    pass


class PoolExhaustedError(Exception):
    """All problems in the pool have been used."""
    pass


def build_pool(
    session_id: str,
    rating_x: int,
    exclusion_set: set[str],
    card_size: int,
    db: Session,
) -> int:
    """
    Fetch problems at rating_x, x+100, x+200, filter exclusions,
    and bulk-insert into problem_pool. Returns total count.

    Raises PoolTooSmallError if the base tier has fewer than
    card_size² * 2 eligible problems.
    """
    tiers = [rating_x, rating_x + 100, rating_x + 200]
    total_inserted = 0

    for tier_rating in tiers:
        raw = fetch_problems(tier_rating, tier_rating)
        eligible = [p for p in raw if p["id"] not in exclusion_set]

        # Validate base tier has enough problems
        if tier_rating == rating_x and len(eligible) < card_size * card_size * 2:
            raise PoolTooSmallError(
                f"Only {len(eligible)} eligible problems at rating {tier_rating}, "
                f"need at least {card_size * card_size * 2}. "
                f"Try a different rating or fewer users."
            )

        rows = [
            ProblemPool(
                session_id=session_id,
                problem_id=p["id"],
                problem_url=p["url"],
                problem_name=p["name"],
                rating=p["rating"],
                used=False,
            )
            for p in eligible
        ]

        # Bulk insert — skip duplicates that may exist from a retry
        for row in rows:
            existing = db.query(ProblemPool).filter_by(
                session_id=session_id,
                problem_id=row.problem_id,
            ).first()
            if not existing:
                db.add(row)
                total_inserted += 1

    db.commit()
    logger.info(f"Pool built for session {session_id}: {total_inserted} problems")
    return total_inserted


def pick_next_problem(
    session_id: str,
    rating: int,
    db: Session,
) -> ProblemPool | None:
    """
    Pick one unused problem from the pool at the given rating.
    Uses FOR UPDATE SKIP LOCKED to prevent concurrent poll races.
    Marks it as used and returns it, or None if pool empty at that tier.
    """
    # PostgreSQL: FOR UPDATE SKIP LOCKED prevents two concurrent polls
    # from picking the same problem
    problem = (
        db.query(ProblemPool)
        .filter_by(session_id=session_id, used=False, rating=rating)
        .with_for_update(skip_locked=True)
        .first()
    )

    if problem:
        problem.used = True
        db.flush()

    return problem


def pick_replacement(
    session_id: str,
    base_rating: int,
    db: Session,
) -> ProblemPool:
    """
    Pick a replacement problem at base_rating + 100.
    Falls back to +200, +300 if the preferred tier is exhausted.
    Raises PoolExhaustedError if no problems remain at any tier.
    """
    for bump in [100, 200, 300, 400, 500]:
        target_rating = base_rating + bump
        problem = pick_next_problem(session_id, target_rating, db)
        if problem:
            return problem

    # Last resort: try same rating
    problem = pick_next_problem(session_id, base_rating, db)
    if problem:
        return problem

    raise PoolExhaustedError(
        f"No problems remaining in pool for session {session_id}"
    )
