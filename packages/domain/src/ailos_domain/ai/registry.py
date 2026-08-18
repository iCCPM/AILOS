"""Role + capability registries — AI_ARCHITECTURE §2 / §2.9.

Strings must come from these tables. Scattered role/capability literals are forbidden.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum

from ailos_domain.ai.errors import (
    IncompatibleRoleCapabilityError,
    RoleCapabilityRequiredError,
    UnknownCapabilityError,
    UnknownRoleError,
)


class AIRole(StrEnum):
    """Six Constitution personas (AI_ARCHITECTURE §2)."""

    TEACHER = "Teacher"
    COACH = "Coach"
    EXAMINER = "Examiner"
    PLANNER = "Planner"
    COMPANION = "Companion"
    PSYCHOLOGIST = "Psychologist"


class AICapability(StrEnum):
    """Capability domains (AI_ARCHITECTURE §2.9 + TP-38 Collecting)."""

    DIAGNOSING = "Diagnosing"
    REVIEWING = "Reviewing"
    GENERATING = "Generating"
    CURATING = "Curating"
    OCR_ANALYSIS = "OCR Analysis"
    COLLECTING = "Collecting"


ROLES: frozenset[str] = frozenset(r.value for r in AIRole)
CAPABILITIES: frozenset[str] = frozenset(c.value for c in AICapability)

# Persona ↔ capability compatibility (AI_ARCHITECTURE §2.9 table).
# Curating may run without a dialogue persona — empty role set means capability-only.
_ROLE_CAPABILITY: Mapping[AICapability, frozenset[AIRole]] = {
    AICapability.DIAGNOSING: frozenset({AIRole.TEACHER}),
    AICapability.REVIEWING: frozenset({AIRole.EXAMINER}),
    AICapability.GENERATING: frozenset({AIRole.EXAMINER}),
    AICapability.CURATING: frozenset(),  # governance; optional persona
    AICapability.OCR_ANALYSIS: frozenset({AIRole.TEACHER, AIRole.EXAMINER}),
    AICapability.COLLECTING: frozenset({AIRole.TEACHER}),
}

# Roles that may interact without an explicit capability (dialogue-only personas).
_DIALOGUE_ONLY_ROLES: frozenset[AIRole] = frozenset(
    {
        AIRole.TEACHER,
        AIRole.COACH,
        AIRole.EXAMINER,
        AIRole.PLANNER,
        AIRole.COMPANION,
        AIRole.PSYCHOLOGIST,
    }
)


def parse_role(raw: str | None) -> AIRole:
    if raw is None or not str(raw).strip():
        raise RoleCapabilityRequiredError("role is required on every AI interaction")
    try:
        return AIRole(raw)
    except ValueError as exc:
        raise UnknownRoleError(f"unknown role {raw!r}; must be one of {sorted(ROLES)}") from exc


def parse_capability(raw: str | None) -> AICapability | None:
    if raw is None or not str(raw).strip():
        return None
    try:
        return AICapability(raw)
    except ValueError as exc:
        raise UnknownCapabilityError(
            f"unknown capability {raw!r}; must be one of {sorted(CAPABILITIES)}"
        ) from exc


def assert_role_capability(*, role: AIRole, capability: AICapability | None) -> None:
    """Refuse undeclared or incompatible role/capability pairs."""
    if capability is None:
        if role not in _DIALOGUE_ONLY_ROLES:
            raise RoleCapabilityRequiredError(
                f"role {role.value!r} requires an explicit capability"
            )
        return
    allowed = _ROLE_CAPABILITY[capability]
    if not allowed:
        # Curating: any declared Constitution role is ok, or none — role already parsed.
        return
    if role not in allowed:
        raise IncompatibleRoleCapabilityError(
            f"role {role.value!r} incompatible with capability {capability.value!r}; "
            f"allowed roles: {sorted(r.value for r in allowed) or ['(none)']}"
        )


def registry_snapshot() -> dict[str, object]:
    """Deterministic registry dump for audits / tests."""
    return {
        "roles": sorted(ROLES),
        "capabilities": sorted(CAPABILITIES),
        "role_capability": {
            cap.value: sorted(r.value for r in roles)
            for cap, roles in _ROLE_CAPABILITY.items()
        },
    }
