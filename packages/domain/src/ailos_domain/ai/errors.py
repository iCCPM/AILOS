"""AI Orchestrator errors (TP-18 / T-P5)."""

from __future__ import annotations


class AIOrchestratorError(ValueError):
    """Base validation / lifecycle failure for AI interactions."""


class RoleCapabilityRequiredError(AIOrchestratorError):
    """Every interaction must declare role (+ capability when required)."""


class UnknownRoleError(AIOrchestratorError):
    """Role string not in the persona registry."""


class UnknownCapabilityError(AIOrchestratorError):
    """Capability string not in the §2.9 registry."""


class IncompatibleRoleCapabilityError(AIOrchestratorError):
    """Declared role/capability pair is not allowed by the registry."""


class OutputValidationError(AIOrchestratorError):
    """JSON schema or knowledge-point existence check failed."""


class CapabilityBoundaryError(AIOrchestratorError):
    """§2.9 capability guard violated (e.g. Diagnosing invented formal gap)."""


class ProposalLifecycleError(AIOrchestratorError):
    """Illegal proposal transition or unknown proposal id."""
