"""Mistake status transitions — authority: AILOS_STATE_MACHINES.md §4.

Illegal migrations raise domain errors; never silent.
"""

from __future__ import annotations

from ailos_domain.mistake.errors import IllegalMistakeTransition
from ailos_domain.mistake.models import MistakeState

# (from_state, to_state) — STATE_MACHINES §4 + §7 reopen (MistakeReopened).
# Resolved → Recurring is MISTAKE_ENGINE §7 / EVENT MistakeReopened (not silent).
_ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        (MistakeState.DETECTED.value, MistakeState.OCR_DONE.value),
        (MistakeState.OCR_DONE.value, MistakeState.CLASSIFIED.value),
        (MistakeState.CLASSIFIED.value, MistakeState.VARIANT_SCHEDULED.value),
        (MistakeState.CLASSIFIED.value, MistakeState.DISPUTED.value),
        (MistakeState.DISPUTED.value, MistakeState.CLASSIFIED.value),
        (MistakeState.VARIANT_SCHEDULED.value, MistakeState.REASSESSED.value),
        (MistakeState.REASSESSED.value, MistakeState.RESOLVED.value),
        (MistakeState.REASSESSED.value, MistakeState.RECURRING.value),
        (MistakeState.RECURRING.value, MistakeState.VARIANT_SCHEDULED.value),
        (MistakeState.RESOLVED.value, MistakeState.RECURRING.value),
    }
)


def assert_transition(from_state: str, to_state: str) -> None:
    if (from_state, to_state) not in _ALLOWED:
        raise IllegalMistakeTransition(
            f"illegal mistake transition {from_state!r} → {to_state!r}"
        )


def allowed_targets(from_state: str) -> frozenset[str]:
    return frozenset(to for frm, to in _ALLOWED if frm == from_state)


def allowed_transitions() -> frozenset[tuple[str, str]]:
    return _ALLOWED
