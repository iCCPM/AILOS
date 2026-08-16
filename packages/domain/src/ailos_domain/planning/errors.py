"""Planning domain errors — CCPM / Buffer / School constraints."""

from __future__ import annotations


class PlanningError(ValueError):
    """Base planning error."""


class IllegalPlanTransition(PlanningError):
    """Plan state machine: illegal migration (STATE_MACHINES §7)."""


class PlanValidationError(PlanningError):
    """Plan fails CCPM invariants (no chain / items outside chain∪buffer)."""


class CriticalChainError(PlanningError):
    """Cannot build a legal critical learning chain."""


class CyclicPrerequisiteError(CriticalChainError):
    """Prerequisite subgraph is not a DAG — content governance error, do not plan."""


class EmptyCriticalChainError(CriticalChainError):
    """U is empty or no path — a plan without a chain is illegal (T-CCPM1)."""
