"""Assessment status transitions — authority: AILOS_STATE_MACHINES.md §3.

Illegal migrations raise domain errors; never silent.
"""

from __future__ import annotations

from ailos_domain.assessment.errors import IllegalAssessmentTransition
from ailos_domain.assessment.models import AssessmentState

# (from_state, to_state) — STATE_MACHINES §3.
_ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        (AssessmentState.CREATED.value, AssessmentState.STARTED.value),
        (AssessmentState.STARTED.value, AssessmentState.SUBMITTED.value),
        (AssessmentState.STARTED.value, AssessmentState.EXPIRED.value),
        (AssessmentState.SUBMITTED.value, AssessmentState.EVALUATED.value),
        (AssessmentState.SUBMITTED.value, AssessmentState.DISPUTED.value),
        (AssessmentState.DISPUTED.value, AssessmentState.EVALUATED.value),
    }
)


def assert_transition(from_state: str, to_state: str) -> None:
    if (from_state, to_state) not in _ALLOWED:
        raise IllegalAssessmentTransition(
            f"illegal assessment transition {from_state!r} → {to_state!r}"
        )


def allowed_targets(from_state: str) -> frozenset[str]:
    return frozenset(to for frm, to in _ALLOWED if frm == from_state)


def allowed_transitions() -> frozenset[tuple[str, str]]:
    return _ALLOWED
