"""ConstraintInstance — CONSTRAINT_MODEL §5 Derived State (T-TOC1).

Field names align with packages/contracts ConstraintInstanceSummary.
algorithm_version is pinned to constraint-score:v1 (CONSTRAINT_MODEL §5).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

ALGORITHM_VERSION = "constraint-score:v1"

# Off-chain Goal Dependency ceiling (CONSTRAINT_MODEL §3): ≤ 0.3; MVP uses 0.2.
OFF_CHAIN_GOAL_DEPENDENCY = 0.2
ON_CHAIN_GOAL_DEPENDENCY = 1.0

# Forgetting due → Urgency floor (CONSTRAINT_MODEL §3).
FORGETTING_DUE_URGENCY_FLOOR = 0.7

# Default exam urgency horizon (days) when Goal does not declare one.
DEFAULT_HORIZON_DAYS = 90.0


class ConstraintType(StrEnum):
    """Seven subject types (§2) + Goal when Active Goal is missing (§4)."""

    KNOWLEDGE = "Knowledge"
    SKILL = "Skill"
    TIME = "Time"
    ATTENTION = "Attention"
    MOTIVATION = "Motivation"
    FORGETTING = "Forgetting"
    EXAM = "Exam"
    GOAL = "Goal"  # missing Active Goal — not a subject Drum


# Tie-break when Score ties (CONSTRAINT_MODEL §2): higher index wins later via order.
TIE_BREAK_RANK: Mapping[ConstraintType, int] = {
    ConstraintType.EXAM: 0,
    ConstraintType.TIME: 1,
    ConstraintType.FORGETTING: 2,
    ConstraintType.KNOWLEDGE: 3,
    ConstraintType.SKILL: 4,
    ConstraintType.ATTENTION: 5,
    ConstraintType.MOTIVATION: 6,
    ConstraintType.GOAL: -1,  # only used when no Active Goal
}

SUBJECT_CONSTRAINT_TYPES: frozenset[ConstraintType] = frozenset(
    {
        ConstraintType.KNOWLEDGE,
        ConstraintType.SKILL,
        ConstraintType.TIME,
        ConstraintType.ATTENTION,
        ConstraintType.MOTIVATION,
        ConstraintType.FORGETTING,
        ConstraintType.EXAM,
    }
)


class ConstraintModelError(ValueError):
    """Invalid ConstraintInstance shape."""


@dataclass(frozen=True, slots=True)
class ConstraintInstance:
    """One scored constraint snapshot row — Derived; replayable from events."""

    constraint_id: str
    student_id: UUID
    goal_id: UUID | None
    type: ConstraintType
    target_ref: str
    impact: float
    urgency: float
    risk: float
    goal_dependency: float
    score: float
    is_drum: bool
    calculated_at: datetime
    twin_version: str
    algorithm_version: str = ALGORITHM_VERSION

    def __post_init__(self) -> None:
        for name, value in (
            ("impact", self.impact),
            ("urgency", self.urgency),
            ("risk", self.risk),
            ("goal_dependency", self.goal_dependency),
            ("score", self.score),
        ):
            if not (0.0 <= value <= 1.0):
                raise ConstraintModelError(f"{name} must be in [0, 1], got {value}")
        if self.algorithm_version != ALGORITHM_VERSION:
            raise ConstraintModelError(
                f"algorithm_version must be {ALGORITHM_VERSION!r}, "
                f"got {self.algorithm_version!r}"
            )
        if not self.constraint_id:
            raise ConstraintModelError("constraint_id must be non-empty")
        if not self.target_ref:
            raise ConstraintModelError("target_ref must be non-empty")
        if not self.twin_version:
            raise ConstraintModelError("twin_version must be non-empty")

    def to_dict(self) -> dict[str, Any]:
        """Shape matches contracts ConstraintInstanceSummary."""
        return {
            "constraint_id": self.constraint_id,
            "student_id": str(self.student_id),
            "goal_id": str(self.goal_id) if self.goal_id else None,
            "type": self.type.value,
            "target_ref": self.target_ref,
            "impact": self.impact,
            "urgency": self.urgency,
            "risk": self.risk,
            "goal_dependency": self.goal_dependency,
            "score": self.score,
            "is_drum": self.is_drum,
            "calculated_at": self.calculated_at.isoformat().replace("+00:00", "Z"),
            "twin_version": self.twin_version,
            "algorithm_version": self.algorithm_version,
        }

    def with_drum(self, is_drum: bool) -> ConstraintInstance:
        return ConstraintInstance(
            constraint_id=self.constraint_id,
            student_id=self.student_id,
            goal_id=self.goal_id,
            type=self.type,
            target_ref=self.target_ref,
            impact=self.impact,
            urgency=self.urgency,
            risk=self.risk,
            goal_dependency=self.goal_dependency,
            score=self.score,
            is_drum=is_drum,
            calculated_at=self.calculated_at,
            twin_version=self.twin_version,
            algorithm_version=self.algorithm_version,
        )


@dataclass(frozen=True, slots=True)
class NextActionHint:
    """Minimal Next Action suggestion from Constraint Engine (§4 / §6)."""

    action: str  # set_goal | rest | recall | elevate | exploit
    rationale: str
    target_ref: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "rationale": self.rationale,
            "target_ref": self.target_ref,
        }


@dataclass(frozen=True, slots=True)
class ConstraintSnapshot:
    """Constraint Layer snapshot after identify (§7 step 4)."""

    twin_version: str
    student_id: UUID
    goal_id: UUID | None
    calculated_at: datetime
    instances: tuple[ConstraintInstance, ...]
    drum_constraint_id: str | None
    algorithm_version: str
    next_action: NextActionHint | None
    chain_node_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        drums = [c for c in self.instances if c.is_drum]
        if len(drums) > 1:
            raise ConstraintModelError("invariant: at most one is_drum=True")
        if drums and self.drum_constraint_id != drums[0].constraint_id:
            raise ConstraintModelError("drum_constraint_id must match is_drum instance")
        if not drums and self.drum_constraint_id is not None:
            raise ConstraintModelError("drum_constraint_id set but no is_drum instance")

    @property
    def drum(self) -> ConstraintInstance | None:
        for c in self.instances:
            if c.is_drum:
                return c
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "twin_version": self.twin_version,
            "student_id": str(self.student_id),
            "goal_id": str(self.goal_id) if self.goal_id else None,
            "calculated_at": self.calculated_at.isoformat().replace("+00:00", "Z"),
            "instances": [c.to_dict() for c in self.instances],
            "drum_constraint_id": self.drum_constraint_id,
            "algorithm_version": self.algorithm_version,
            "next_action": self.next_action.to_dict() if self.next_action else None,
            "chain_node_ids": list(self.chain_node_ids),
        }
