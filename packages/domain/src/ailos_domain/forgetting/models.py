"""FSRS memory card state — DATABASE_SCHEMA §5 FSRS columns + OD-FSRS-GRAIN."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

ALGORITHM_FSRS = "fsrs:v6"
DEFAULT_FSRS_COMPETENCY = "recall"  # OD-FSRS-GRAIN default axis


@dataclass(frozen=True, slots=True)
class FsrsCardKey:
    """One FSRS card: (student, knowledge_point, competency) with explicit grain."""

    student_id: UUID
    knowledge_point_id: str
    competency: str
    grain: str

    def __post_init__(self) -> None:
        if self.grain not in ("l4", "l2_fallback"):
            raise ValueError(f"grain must be l4|l2_fallback, got {self.grain!r}")
        if not self.knowledge_point_id:
            raise ValueError("knowledge_point_id must be non-empty")


@dataclass(frozen=True, slots=True)
class FsrsMemoryState:
    """Domain projection of FSRS D/S/R/due — never a single mastery scalar."""

    key: FsrsCardKey
    stability_days: float | None
    difficulty: float | None
    retrievability: float
    fsrs_due_at: datetime | None
    last_rating: int | None
    last_review_at: datetime | None
    algorithm_fsrs: str
    # Official Card serialization for deterministic round-trips.
    card_payload: Mapping[str, Any]

    def to_mastery_fsrs_fields(self) -> dict[str, object]:
        """Subset aligned with mastery_state FSRS columns (SCHEMA §5)."""
        return {
            "knowledge_point_id": self.key.knowledge_point_id,
            "retrievability": self.retrievability,
            "stability_days": self.stability_days,
            "difficulty": self.difficulty,
            "fsrs_due_at": self.fsrs_due_at.isoformat() if self.fsrs_due_at else None,
            "last_rating": self.last_rating,
            "grain": self.key.grain,
            "algorithm_fsrs": self.algorithm_fsrs,
        }
