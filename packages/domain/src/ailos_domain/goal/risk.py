"""AtRisk rules interface — deterministic risk (STATE_MACHINES §1).

Full risk rules land with Planning/Constraint TPs; TP-11 exposes the hook only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from ailos_domain.goal.errors import GoalError
from ailos_domain.goal.models import GoalState, LearningGoal


class AtRiskRule(Protocol):
    """Deterministic predicate — never an LLM."""

    def should_mark_at_risk(self, goal: LearningGoal, context: Mapping[str, Any]) -> bool:
        ...


@dataclass(frozen=True, slots=True)
class PlaceholderAtRiskRule:
    """TP-11 placeholder: never auto-triggers; callers may force via mark_at_risk."""

    def should_mark_at_risk(self, goal: LearningGoal, context: Mapping[str, Any]) -> bool:
        del context
        return False


@dataclass(frozen=True, slots=True)
class ForceAtRiskRule:
    """Test / explicit command helper that always requests AtRisk."""

    def should_mark_at_risk(self, goal: LearningGoal, context: Mapping[str, Any]) -> bool:
        del context
        return goal.state == GoalState.ACTIVE


def evaluate_at_risk(
    goal: LearningGoal,
    context: Mapping[str, Any] | None = None,
    *,
    rule: AtRiskRule | None = None,
) -> bool:
    """Return whether mark_at_risk should fire. Default rule is a no-op placeholder."""
    if goal.state != GoalState.ACTIVE:
        return False
    active_rule = rule if rule is not None else PlaceholderAtRiskRule()
    return bool(active_rule.should_mark_at_risk(goal, dict(context or {})))


class AtRiskNotIndicated(GoalError):
    """Risk rule did not indicate AtRisk; refuse silent mark."""
