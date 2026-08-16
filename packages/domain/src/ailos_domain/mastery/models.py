"""BKT skill state + immutable MasterySnapshot — DATABASE_SCHEMA §5."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from ailos_domain.mastery.blend import BLEND_FORMULA_VERSION

ALGORITHM_BKT = "bkt:v1"
TWIN_VERSION_P1 = "twin:v1"


@dataclass(frozen=True, slots=True)
class BktParams:
    """Fixed 4-parameter BKT (Corbett–Anderson family). Versioned as ``bkt:v1``."""

    p_init: float
    p_learn: float
    p_slip: float
    p_guess: float

    def __post_init__(self) -> None:
        for name, value in (
            ("p_init", self.p_init),
            ("p_learn", self.p_learn),
            ("p_slip", self.p_slip),
            ("p_guess", self.p_guess),
        ):
            if not (0.0 <= value <= 1.0):
                raise ValueError(f"{name} must be in [0, 1], got {value!r}")


# Literature defaults (Corbett–Anderson band); pinned for golden vectors.
DEFAULT_BKT_PARAMS = BktParams(p_init=0.2, p_learn=0.1, p_slip=0.1, p_guess=0.2)


@dataclass(frozen=True, slots=True)
class BktSkillKey:
    """One BKT skill: (student, knowledge_point) with explicit grain."""

    student_id: UUID
    knowledge_point_id: str
    grain: str

    def __post_init__(self) -> None:
        if self.grain not in ("l4", "l2_fallback"):
            raise ValueError(f"grain must be l4|l2_fallback, got {self.grain!r}")
        if not self.knowledge_point_id:
            raise ValueError("knowledge_point_id must be non-empty")


@dataclass(frozen=True, slots=True)
class BktSkillState:
    """Domain BKT projection — continuous ``p_know``, never accuracy-as-mastery."""

    key: BktSkillKey
    p_know: float
    params: BktParams
    algorithm_bkt: str
    observation_count: int
    confidence_of_estimate: float
    transfer_readiness: float
    updated_at: datetime
    last_event_id: UUID | None

    def __post_init__(self) -> None:
        if not (0.0 <= self.p_know <= 1.0):
            raise ValueError(f"p_know must be in [0, 1], got {self.p_know!r}")
        if self.observation_count < 0:
            raise ValueError("observation_count must be >= 0")
        if self.algorithm_bkt != ALGORITHM_BKT:
            raise ValueError(f"algorithm_bkt must be {ALGORITHM_BKT!r}")
        if self.updated_at.tzinfo is None:
            raise ValueError("updated_at must be timezone-aware")

    def to_bkt_fields(self) -> dict[str, object]:
        """Subset aligned with mastery_state BKT columns (SCHEMA §5)."""
        return {
            "knowledge_point_id": self.key.knowledge_point_id,
            "p_know": self.p_know,
            "p_init": self.params.p_init,
            "p_learn": self.params.p_learn,
            "p_slip": self.params.p_slip,
            "p_guess": self.params.p_guess,
            "grain": self.key.grain,
            "algorithm_bkt": self.algorithm_bkt,
            "confidence_of_estimate": self.confidence_of_estimate,
            "transfer_readiness": self.transfer_readiness,
        }


@dataclass(frozen=True, slots=True)
class MasterySnapshot:
    """Immutable mastery snapshot (SCHEMA §5 mastery_snapshot). Never mutate in place."""

    snapshot_id: UUID
    taken_at: datetime
    twin_version: str
    student_id: UUID
    knowledge_point_id: str
    grain: str
    p_know: float
    p_init: float
    p_learn: float
    p_slip: float
    p_guess: float
    algorithm_bkt: str
    # FSRS columns present for schema alignment; defaults until an FSRS card is merged.
    retrievability: float
    stability_days: float | None
    difficulty: float | None
    fsrs_due_at: datetime | None
    last_rating: int | None
    algorithm_fsrs: str
    transfer_readiness: float
    confidence_of_estimate: float
    last_event_id: UUID | None
    observation_count: int
    # TP-10 AC: formula version must be recorded on every immutable snapshot.
    blend_formula_version: str = BLEND_FORMULA_VERSION

    def __post_init__(self) -> None:
        if self.taken_at.tzinfo is None:
            raise ValueError("taken_at must be timezone-aware")
        if self.grain not in ("l4", "l2_fallback"):
            raise ValueError(f"grain must be l4|l2_fallback, got {self.grain!r}")
        if not (0.0 <= self.p_know <= 1.0):
            raise ValueError(f"p_know must be in [0, 1], got {self.p_know!r}")
        if self.blend_formula_version != BLEND_FORMULA_VERSION:
            raise ValueError(
                f"blend_formula_version must be {BLEND_FORMULA_VERSION!r}, "
                f"got {self.blend_formula_version!r}"
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": str(self.snapshot_id),
            "taken_at": self.taken_at.isoformat(),
            "twin_version": self.twin_version,
            "student_id": str(self.student_id),
            "knowledge_point_id": self.knowledge_point_id,
            "grain": self.grain,
            "p_know": self.p_know,
            "p_init": self.p_init,
            "p_learn": self.p_learn,
            "p_slip": self.p_slip,
            "p_guess": self.p_guess,
            "algorithm_bkt": self.algorithm_bkt,
            "retrievability": self.retrievability,
            "stability_days": self.stability_days,
            "difficulty": self.difficulty,
            "fsrs_due_at": self.fsrs_due_at.isoformat() if self.fsrs_due_at else None,
            "last_rating": self.last_rating,
            "algorithm_fsrs": self.algorithm_fsrs,
            "transfer_readiness": self.transfer_readiness,
            "confidence_of_estimate": self.confidence_of_estimate,
            "last_event_id": str(self.last_event_id) if self.last_event_id else None,
            "observation_count": self.observation_count,
            "blend_formula_version": self.blend_formula_version,
        }
