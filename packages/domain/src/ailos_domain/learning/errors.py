"""LearningTask / StudySession domain errors — illegal transitions must not be silent."""

from __future__ import annotations


class LearningError(ValueError):
    """Base for Learning aggregate validation failures."""


class IllegalTaskTransition(LearningError):
    """Transition not listed in STATE_MACHINES §2."""


class SkipNotConfirmed(LearningError):
    """Skip requires explicit confirmation (STATE_MACHINES §2 parenthesis note)."""


class TaskCompletedImmutable(LearningError):
    """Completed tasks never resurrect; create a new Task instead."""


class IllegalSessionTransition(LearningError):
    """StudySession open/close lifecycle violation."""


class SessionNotOpen(LearningError):
    """Operation requires an open StudySession."""
