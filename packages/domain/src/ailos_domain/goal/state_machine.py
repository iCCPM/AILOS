"""Goal status transitions — authority: AILOS_STATE_MACHINES.md §1.

Illegal migrations raise domain errors; never silent.
"""

from __future__ import annotations

from ailos_domain.goal.errors import IllegalGoalTransition
from ailos_domain.goal.models import GoalState

# (from_state, to_state) — only paths shown in STATE_MACHINES §1.
_ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        (GoalState.DRAFT.value, GoalState.ACTIVE.value),
        (GoalState.DRAFT.value, GoalState.ABANDONED.value),
        (GoalState.ACTIVE.value, GoalState.PAUSED.value),
        (GoalState.ACTIVE.value, GoalState.AT_RISK.value),
        (GoalState.ACTIVE.value, GoalState.ACHIEVED.value),
        (GoalState.ACTIVE.value, GoalState.ABANDONED.value),
        (GoalState.PAUSED.value, GoalState.ACTIVE.value),
        (GoalState.PAUSED.value, GoalState.ABANDONED.value),
        (GoalState.AT_RISK.value, GoalState.ACTIVE.value),
        (GoalState.AT_RISK.value, GoalState.ABANDONED.value),
    }
)


def assert_transition(from_state: str, to_state: str) -> None:
    if (from_state, to_state) not in _ALLOWED:
        raise IllegalGoalTransition(
            f"illegal goal transition {from_state!r} → {to_state!r}"
        )


def allowed_targets(from_state: str) -> frozenset[str]:
    return frozenset(to for frm, to in _ALLOWED if frm == from_state)


def allowed_transitions() -> frozenset[tuple[str, str]]:
    return _ALLOWED
