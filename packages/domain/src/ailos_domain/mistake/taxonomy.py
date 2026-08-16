"""error_type (8) + root_family (5) — authority: MISTAKE_ENGINE §2.

AI proposals must map into ErrorType before Classified commit (Hybrid).
root_family is derived from error_type; override is allowed with audit.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum

from ailos_domain.mistake.errors import MistakeClassificationError


class ErrorType(StrEnum):
    """MISTAKE_ENGINE §2 — sole authority; validators accept only this table."""

    KNOWLEDGE = "Knowledge"
    CALCULATION = "Calculation"
    READING = "Reading"
    CARELESS = "Careless"
    LOGIC = "Logic"
    METHOD = "Method"
    EXPRESSION = "Expression"
    TRANSFER = "Transfer"


class RootFamily(StrEnum):
    """Five planning families derived from error_type (§2)."""

    CONCEPTUAL = "Conceptual"  # 概念性
    CALCULATION = "Calculation"  # 计算性
    READING = "Reading"  # 审题性
    STRATEGY = "Strategy"  # 策略性
    TRANSFER = "Transfer"  # 迁移性


ERROR_TYPES: frozenset[str] = frozenset(e.value for e in ErrorType)
ROOT_FAMILIES: frozenset[str] = frozenset(f.value for f in RootFamily)

# §2 derivation table (authoritative default).
_ERROR_TO_FAMILY: Mapping[ErrorType, RootFamily] = {
    ErrorType.KNOWLEDGE: RootFamily.CONCEPTUAL,
    ErrorType.CALCULATION: RootFamily.CALCULATION,
    ErrorType.READING: RootFamily.READING,
    ErrorType.CARELESS: RootFamily.READING,
    ErrorType.LOGIC: RootFamily.STRATEGY,
    ErrorType.METHOD: RootFamily.STRATEGY,
    ErrorType.EXPRESSION: RootFamily.STRATEGY,
    ErrorType.TRANSFER: RootFamily.TRANSFER,
}

# Confidence below this → Disputed, no variant schedule (§3).
CLASSIFY_CONFIDENCE_THRESHOLD = 0.6


def parse_error_type(raw: str) -> ErrorType:
    """Reject any value outside the 8-value table."""
    try:
        return ErrorType(raw)
    except ValueError as exc:
        raise MistakeClassificationError(
            f"error_type must be one of {sorted(ERROR_TYPES)}; got {raw!r}"
        ) from exc


def derive_root_family(error_type: ErrorType | str) -> RootFamily:
    et = error_type if isinstance(error_type, ErrorType) else parse_error_type(error_type)
    return _ERROR_TO_FAMILY[et]


def resolve_root_family(
    error_type: ErrorType | str,
    *,
    override: RootFamily | str | None = None,
) -> tuple[RootFamily, bool]:
    """Return (family, overridden). Override must still be one of the 5 families."""
    derived = derive_root_family(error_type)
    if override is None:
        return derived, False
    family = (
        override if isinstance(override, RootFamily) else _parse_root_family(override)
    )
    return family, family is not derived


def _parse_root_family(raw: str) -> RootFamily:
    try:
        return RootFamily(raw)
    except ValueError as exc:
        raise MistakeClassificationError(
            f"root_family must be one of {sorted(ROOT_FAMILIES)}; got {raw!r}"
        ) from exc


def assert_careless_requires_l4(
    error_type: ErrorType | str,
    *,
    has_l4_binding: bool,
) -> None:
    """§2 / §3: Careless must not be used alone without L4 binding."""
    et = error_type if isinstance(error_type, ErrorType) else parse_error_type(error_type)
    if et is ErrorType.CARELESS and not has_l4_binding:
        raise MistakeClassificationError(
            "Careless requires an L4 knowledge-point binding (cannot use alone)"
        )
