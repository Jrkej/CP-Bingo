"""
SQLAlchemy ORM models for CP Bingo.

Tables:
  - GameSession: one row per game
  - BoardCell: one row per cell in the bingo grid
  - ProblemPool: pre-fetched problems per session (persisted for serverless)
  - SubmissionCache: tracks processed CF submission IDs
"""

from sqlalchemy import (
    Column, Integer, BigInteger, Text, Boolean, ForeignKey, Index
)
from sqlalchemy.dialects.postgresql import JSONB
from api.db import Base


class GameSession(Base):
    """A single bingo game session between two teams."""
    __tablename__ = "sessions"

    id = Column(Text, primary_key=True)                    # UUID v4
    team_a = Column(JSONB, nullable=False)                 # ["handle1", "handle2"]
    team_b = Column(JSONB, nullable=False)
    rating = Column(Integer, nullable=False)                # starting rating x
    card_size = Column(Integer, nullable=False)             # 3, 4, or 5
    duration = Column(Integer, nullable=False)              # seconds
    started_at = Column(BigInteger, nullable=False)         # Unix timestamp UTC
    ended_at = Column(BigInteger, nullable=True)
    winner = Column(Text, nullable=True)                    # 'A', 'B', 'DRAW'
    status = Column(Text, nullable=False, default="initializing")  # initializing|active|finished


class BoardCell(Base):
    """One cell in the bingo grid. Solved cells retain their data; a new
    replacement row is inserted with the same (row, col) position."""
    __tablename__ = "board_cells"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Text, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    row = Column(Integer, nullable=False)
    col = Column(Integer, nullable=False)
    problem_id = Column(Text, nullable=False)               # e.g. "1900A"
    problem_url = Column(Text, nullable=False)
    problem_name = Column(Text, nullable=False)
    rating = Column(Integer, nullable=False)
    solved_by = Column(Text, nullable=True)                  # CF handle
    team = Column(Text, nullable=True)                       # 'A' or 'B'
    solved_at = Column(BigInteger, nullable=True)            # Unix timestamp
    placed_at = Column(BigInteger, nullable=False)           # ⚠️ see careful.md §5.7

    __table_args__ = (
        Index("idx_board_cells_session", "session_id"),
    )


class ProblemPool(Base):
    """Pre-fetched problems per session. Persisted in DB so the pool
    survives serverless cold starts."""
    __tablename__ = "problem_pool"

    session_id = Column(Text, ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True)
    problem_id = Column(Text, primary_key=True)
    problem_url = Column(Text, nullable=False)
    problem_name = Column(Text, nullable=False)
    rating = Column(Integer, nullable=False)
    used = Column(Boolean, nullable=False, default=False)

    __table_args__ = (
        Index("idx_pool_session_unused", "session_id", "used", "rating"),
    )


class SubmissionCache(Base):
    """Tracks processed CF submission IDs to prevent double-processing."""
    __tablename__ = "submission_cache"

    session_id = Column(Text, primary_key=True)
    handle = Column(Text, primary_key=True)
    submission_id = Column(BigInteger, primary_key=True)

    __table_args__ = (
        Index("idx_sub_cache_session_handle", "session_id", "handle"),
    )
