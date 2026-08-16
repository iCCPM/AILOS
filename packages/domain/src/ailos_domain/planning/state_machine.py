"""Plan status transitions — authority: AILOS_STATE_MACHINES.md §7.

Solving → Active → Adapted (new version Active, old Superceded)
Solving → Failed
"""

from __future__ import annotations

from ailos_domain.planning.errors import IllegalPlanTransition
from ailos_domain.planning.models import PlanState

# (from_state, to_state)
_ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        (PlanState.SOLVING.value, PlanState.ACTIVE.value),
        (PlanState.SOLVING.value, PlanState.FAILED.value),
        (PlanState.ACTIVE.value, PlanState.SUPERCEDED.value),
        # Adapted is recorded on the *new* plan becoming Active; old → Superceded.
        # Allow Active → Adapted only as an event annotation path on the new version
        # before it settles Active (service uses Active directly for new version).
        (PlanState.SOLVING.value, PlanState.ADAPTED.value),
        (PlanState.ADAPTED.value, PlanState.ACTIVE.value),
        (PlanState.ADAPTED.value, PlanState.SUPERCEDED.value),
    }
)


def assert_transition(from_state: str, to_state: str) -> None:
    if (from_state, to_state) not in _ALLOWED:
        raise IllegalPlanTransition(
            f"illegal plan transition {from_state!r} → {to_state!r}"
        )


def allowed_targets(from_state: str) -> frozenset[str]:
    return frozenset(to for frm, to in _ALLOWED if frm == from_state)


def allowed_transitions() -> frozenset[tuple[str, str]]:
    return _ALLOWED
