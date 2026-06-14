"""
Pydantic request/response schemas for CP Bingo REST API.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional
import re

# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class SessionCreateRequest(BaseModel):
    """POST /api/session/create body."""
    team_a: list[str] = Field(..., min_length=1, description="CF handles for Team A")
    team_b: list[str] = Field(..., min_length=1, description="CF handles for Team B")
    rating: int = Field(..., ge=800, le=3500, description="Starting problem rating")
    card_size: int = Field(..., ge=3, le=5, description="Board size (3, 4, or 5)")
    duration: int = Field(..., ge=60, le=7200, description="Game duration in seconds")

    @field_validator("team_a", "team_b", mode="before")
    @classmethod
    def strip_handles(cls, v):
        if isinstance(v, str):
            v = [h.strip() for h in v.split(",") if h.strip()]
        return [h.strip() for h in v if h.strip()]

    @field_validator("team_a", "team_b")
    @classmethod
    def validate_handle_format(cls, v):
        pattern = re.compile(r"^[a-zA-Z0-9_.\-]+$")
        for handle in v:
            if not pattern.match(handle):
                raise ValueError(f"Invalid CF handle format: '{handle}'")
        return v

    @field_validator("rating")
    @classmethod
    def rating_step(cls, v):
        if v % 100 != 0:
            raise ValueError("Rating must be a multiple of 100")
        return v


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class SessionCreateResponse(BaseModel):
    session_id: str
    status: str


class CellResponse(BaseModel):
    """Single cell in the board."""
    id: int
    row: int
    col: int
    problem_id: str
    problem_url: str
    problem_name: str
    rating: int
    solved_by: Optional[str] = None
    team: Optional[str] = None
    solved_at: Optional[int] = None
    placed_at: int
    conqueror: Optional[str] = None


class BoardResponse(BaseModel):
    """Full board state returned by GET /api/board/{id}."""
    session_id: str
    status: str
    started_at: int
    duration: int
    card_size: int
    scores: dict
    cells: list[CellResponse]


class SessionStatusResponse(BaseModel):
    session_id: str
    status: str
    team_a: list[str]
    team_b: list[str]
    rating: int
    card_size: int
    duration: int
    started_at: int
    winner: Optional[str] = None


class ResultResponse(BaseModel):
    session_id: str
    winner: Optional[str] = None
    scores: dict
    ended_at: Optional[int] = None
    cells: list[CellResponse]


class PollResponse(BaseModel):
    status: str
    message: str = ""
