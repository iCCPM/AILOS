"""Planning policy config — infrastructure, not domain state (TP-28).

Defaults match legacy TP-13/29 windows (48h exam / 24h homework).
Changes take effect on the next ``evaluate_school_priority`` / Planning call.
Never emits domain events; never enters Evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

# Default hours (legacy behavior). Not the sole runtime source — see get_planning_policy().
DEFAULT_EXAM_PRIORITY_HOURS = 48.0
DEFAULT_HOMEWORK_DUE_HOURS = 24.0


@dataclass(frozen=True, slots=True)
class PlanningPolicy:
    """School-priority window lengths in hours."""

    exam_priority_hours: float = DEFAULT_EXAM_PRIORITY_HOURS
    homework_due_hours: float = DEFAULT_HOMEWORK_DUE_HOURS

    def __post_init__(self) -> None:
        if self.exam_priority_hours < 0:
            raise ValueError("exam_priority_hours must be >= 0")
        if self.homework_due_hours < 0:
            raise ValueError("homework_due_hours must be >= 0")

    @property
    def exam_priority_horizon(self) -> timedelta:
        return timedelta(hours=self.exam_priority_hours)

    @property
    def homework_due_horizon(self) -> timedelta:
        return timedelta(hours=self.homework_due_hours)

    def to_dict(self) -> dict[str, Any]:
        return {
            "exam_priority_hours": self.exam_priority_hours,
            "homework_due_hours": self.homework_due_hours,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PlanningPolicy:
        return cls(
            exam_priority_hours=float(
                data.get("exam_priority_hours", DEFAULT_EXAM_PRIORITY_HOURS)
            ),
            homework_due_hours=float(
                data.get("homework_due_hours", DEFAULT_HOMEWORK_DUE_HOURS)
            ),
        )


_current: PlanningPolicy = PlanningPolicy()


def get_planning_policy() -> PlanningPolicy:
    """Active planning windows (process-local infra config)."""
    return _current


def set_planning_policy(policy: PlanningPolicy) -> PlanningPolicy:
    global _current
    _current = policy
    return _current


def reset_planning_policy() -> None:
    """Restore defaults — used by tests."""
    global _current
    _current = PlanningPolicy()
