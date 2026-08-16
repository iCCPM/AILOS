"""Goal domain errors — illegal transitions must not be silent (STATE_MACHINES)."""

from __future__ import annotations


class GoalError(ValueError):
    """Base for Goal aggregate validation failures."""


class IllegalGoalTransition(GoalError):
    """Transition not listed in STATE_MACHINES §1."""


class GoalActivationGateError(GoalError):
    """Draft→Active entry conditions unmet."""


class GoalAchievedRejected(GoalError):
    """Achieved criteria not satisfied (incl. tasks-only reverse gate)."""


class GoalSubjectNotEnabledError(GoalError):
    """subject_target_profiles.subject ∉ student_profile.enabled_subjects."""
