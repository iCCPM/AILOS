"""Mistake domain errors — illegal transitions and gate failures must not be silent."""

from __future__ import annotations


class MistakeError(ValueError):
    """Base for Mistake aggregate validation failures."""


class IllegalMistakeTransition(MistakeError):
    """Transition not listed in STATE_MACHINES §4."""


class MistakeClassificationError(MistakeError):
    """error_type / KP / confidence gates for Classified commit failed."""


class MistakeResolutionRejected(MistakeError):
    """Resolved criteria unmet (铁律 7 / MISTAKE_ENGINE §6)."""


class MistakeScheduleError(MistakeError):
    """FSRS reassessment scheduling failure."""
