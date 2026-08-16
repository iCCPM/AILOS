"""LearningTask status transitions — authority: AILOS_STATE_MACHINES.md §2.

Illegal migrations raise domain errors; never silent.
"""

from __future__ import annotations

from ailos_domain.learning.errors import IllegalTaskTransition, TaskCompletedImmutable
from ailos_domain.learning.models import TaskState

# (from_state, to_state) — only paths shown in STATE_MACHINES §2.
_ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        (TaskState.PLANNED.value, TaskState.AVAILABLE.value),
        (TaskState.AVAILABLE.value, TaskState.IN_PROGRESS.value),
        (TaskState.AVAILABLE.value, TaskState.SKIPPED.value),
        (TaskState.AVAILABLE.value, TaskState.EXPIRED.value),
        (TaskState.IN_PROGRESS.value, TaskState.COMPLETED.value),
        (TaskState.IN_PROGRESS.value, TaskState.EXPIRED.value),
        (TaskState.IN_PROGRESS.value, TaskState.SKIPPED.value),
    }
)


def assert_transition(from_state: str, to_state: str) -> None:
    if from_state == TaskState.COMPLETED.value and to_state != TaskState.COMPLETED.value:
        raise TaskCompletedImmutable(
            "Completed task must not resurrect; create a new Task for re-practice"
        )
    if (from_state, to_state) not in _ALLOWED:
        raise IllegalTaskTransition(
            f"illegal task transition {from_state!r} → {to_state!r}"
        )


def allowed_targets(from_state: str) -> frozenset[str]:
    return frozenset(to for frm, to in _ALLOWED if frm == from_state)


def allowed_transitions() -> frozenset[tuple[str, str]]:
    return _ALLOWED
