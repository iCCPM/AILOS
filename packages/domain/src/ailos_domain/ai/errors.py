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


class ProviderError(AIOrchestratorError):
    """Live LLM provider failure — never silently fall back to stub (TP-31).

    ``detail`` must be sanitized (no raw API key). Categories:
    ``network`` / ``auth`` / ``rate_limit`` / ``format`` / ``config``.
    """

    def __init__(
        self,
        detail: str,
        *,
        category: str,
        http_status: int | None = None,
        provider: str | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.category = category
        self.http_status = http_status
        self.provider = provider
