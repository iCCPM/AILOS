"""Evidence weight table — deterministic config (OD-EVIDENCE-WEIGHTS defaults).

LLM must never produce or override these weights (T-P4 / Deterministic Boundary).
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum


class EvidenceType(StrEnum):
    """Evidence kinds from DATA_EVIDENCE_STATE_MODEL §3."""

    INDEPENDENT_CORRECT = "IndependentCorrect"
    SPACED_CORRECT = "SpacedCorrect"
    TRANSFER_CORRECT = "TransferCorrect"
    VARIANT_CORRECT = "VariantCorrect"
    EXPLANATION_ADEQUATE = "ExplanationAdequate"
    APPLICATION_SUCCESS = "ApplicationSuccess"
    SCAFFOLDED_CORRECT = "ScaffoldedCorrect"
    TIME_ON_TASK = "TimeOnTask"
    FAILURE = "Failure"
    CARELESS_ERROR = "CarelessError"


# Version pin for snapshots / audit (TP-07 Tests: 权重表快照).
WEIGHT_TABLE_VERSION = "evidence-weights:v1"

# polarity implied by type when not overridden by validity rules
_POSITIVE = "+"
_NEGATIVE = "-"
_NEUTRAL = "0"

# Authority: docs/AILOS_DATA_EVIDENCE_STATE_MODEL.md §3 table.
EVIDENCE_WEIGHTS_V1: Mapping[str, float] = {
    EvidenceType.INDEPENDENT_CORRECT.value: 1.00,
    EvidenceType.SPACED_CORRECT.value: 1.00,
    EvidenceType.TRANSFER_CORRECT.value: 0.95,
    EvidenceType.VARIANT_CORRECT.value: 0.85,
    EvidenceType.EXPLANATION_ADEQUATE.value: 0.80,
    EvidenceType.APPLICATION_SUCCESS.value: 0.90,
    EvidenceType.SCAFFOLDED_CORRECT.value: 0.35,
    EvidenceType.TIME_ON_TASK.value: 0.00,
    EvidenceType.FAILURE.value: 1.00,
    EvidenceType.CARELESS_ERROR.value: 0.25,
}

DEFAULT_POLARITY: Mapping[str, str] = {
    EvidenceType.INDEPENDENT_CORRECT.value: _POSITIVE,
    EvidenceType.SPACED_CORRECT.value: _POSITIVE,
    EvidenceType.TRANSFER_CORRECT.value: _POSITIVE,
    EvidenceType.VARIANT_CORRECT.value: _POSITIVE,
    EvidenceType.EXPLANATION_ADEQUATE.value: _POSITIVE,
    EvidenceType.APPLICATION_SUCCESS.value: _POSITIVE,
    EvidenceType.SCAFFOLDED_CORRECT.value: _POSITIVE,
    EvidenceType.TIME_ON_TASK.value: _NEUTRAL,
    EvidenceType.FAILURE.value: _NEGATIVE,
    EvidenceType.CARELESS_ERROR.value: _NEGATIVE,
}


class UnknownEvidenceTypeError(ValueError):
    """Type not present in the deterministic weight table."""


def lookup_weight(evidence_type: str, *, table: Mapping[str, float] | None = None) -> float:
    """Resolve weight from the versioned table only — never from LLM output."""
    weights = table if table is not None else EVIDENCE_WEIGHTS_V1
    if evidence_type not in weights:
        raise UnknownEvidenceTypeError(
            f"unknown evidence type {evidence_type!r}; "
            f"known={sorted(weights)}"
        )
    return float(weights[evidence_type])


def default_polarity(evidence_type: str) -> str:
    if evidence_type not in DEFAULT_POLARITY:
        raise UnknownEvidenceTypeError(f"unknown evidence type {evidence_type!r}")
    return DEFAULT_POLARITY[evidence_type]


def weight_table_snapshot() -> dict[str, object]:
    """Frozen view for regression tests (PHASE0 TP-07 Tests)."""
    return {
        "version": WEIGHT_TABLE_VERSION,
        "weights": dict(sorted(EVIDENCE_WEIGHTS_V1.items())),
        "polarities": dict(sorted(DEFAULT_POLARITY.items())),
    }
