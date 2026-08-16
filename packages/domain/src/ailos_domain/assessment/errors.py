"""Assessment domain errors — illegal transitions must not be silent."""

from __future__ import annotations


class AssessmentError(ValueError):
    """Base for Assessment aggregate validation failures."""


class IllegalAssessmentTransition(AssessmentError):
    """Transition not listed in STATE_MACHINES §3."""


class AssessmentGradingError(AssessmentError):
    """Objective grading or Hybrid proposal validation failure."""


class ScaffoldPolicyError(AssessmentError):
    """hint_level / allowed_scaffold policy violation (hard reject)."""
