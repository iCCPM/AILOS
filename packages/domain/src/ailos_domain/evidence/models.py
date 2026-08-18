"""Evidence entity — DATABASE_SCHEMA §6 + DATA_EVIDENCE_STATE_MODEL §3."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.evidence.weights import (
    WEIGHT_TABLE_VERSION,
    default_polarity,
    lookup_weight,
)
from ailos_domain.knowledge.skill import CANONICAL_BLOOM_LEVELS


class EvidenceStatus(StrEnum):
    """STATE_MACHINES §5 + SCHEMA §6 (rejected from Proposed→Rejected)."""

    PROPOSED = "proposed"
    COMMITTED = "committed"
    REJECTED = "rejected"
    DISPUTED = "disputed"
    SUPERSEDED = "superseded"


class EvidenceError(ValueError):
    """Invalid evidence fields or illegal knowledge binding."""


@dataclass(frozen=True, slots=True)
class Evidence:
    evidence_id: UUID
    student_id: UUID
    event_ids: tuple[UUID, ...]
    knowledge_point_ids: tuple[str, ...]
    competency: str
    type: str
    polarity: str
    weight: float
    validity: Mapping[str, Any]
    confidence: float
    status: str
    algorithm: str
    created_at: datetime
    weight_table_version: str = WEIGHT_TABLE_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "validity", dict(self.validity))
        if self.status not in {s.value for s in EvidenceStatus}:
            raise EvidenceError(f"unknown status {self.status!r}")
        if self.competency not in CANONICAL_BLOOM_LEVELS:
            raise EvidenceError(f"unknown competency {self.competency!r}")
        if self.polarity not in ("+", "-", "0"):
            raise EvidenceError("polarity must be '+', '-', or '0'")
        if not (0.0 <= self.weight <= 1.0):
            raise EvidenceError("weight must be in [0, 1]")
        if not (0.0 <= self.confidence <= 1.0):
            raise EvidenceError("confidence must be in [0, 1]")
        if not self.knowledge_point_ids:
            raise EvidenceError("knowledge_point_ids must be non-empty")
        if not self.event_ids:
            raise EvidenceError("event_ids must be non-empty")
        if self.created_at.tzinfo is None:
            raise EvidenceError("created_at must be timezone-aware")

    def to_dict(self) -> dict[str, Any]:
        """Shape matches DATABASE_SCHEMA §6 (+ weight_table_version audit)."""
        return {
            "evidence_id": str(self.evidence_id),
            "student_id": str(self.student_id),
            "event_ids": [str(i) for i in self.event_ids],
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "competency": self.competency,
            "type": self.type,
            "polarity": self.polarity,
            "weight": self.weight,
            "validity": dict(self.validity),
            "confidence": self.confidence,
            "status": self.status,
            "algorithm": self.algorithm,
            "created_at": self.created_at.isoformat(),
            "weight_table_version": self.weight_table_version,
        }

    def with_status(self, status: str) -> Evidence:
        return Evidence(
            evidence_id=self.evidence_id,
            student_id=self.student_id,
            event_ids=self.event_ids,
            knowledge_point_ids=self.knowledge_point_ids,
            competency=self.competency,
            type=self.type,
            polarity=self.polarity,
            weight=self.weight,
            validity=self.validity,
            confidence=self.confidence,
            status=status,
            algorithm=self.algorithm,
            created_at=self.created_at,
            weight_table_version=self.weight_table_version,
        )


def build_evidence(
    *,
    student_id: UUID,
    event_ids: tuple[UUID, ...] | list[UUID],
    knowledge_point_ids: tuple[str, ...] | list[str],
    competency: str,
    evidence_type: str,
    confidence: float,
    validity: Mapping[str, Any] | None = None,
    evidence_id: UUID | None = None,
    created_at: datetime | None = None,
    algorithm: str = "rule:v1",
    status: str = EvidenceStatus.PROPOSED.value,
) -> Evidence:
    """Construct Evidence with weight/polarity from the deterministic table only."""
    weight = lookup_weight(evidence_type)
    polarity = default_polarity(evidence_type)
    return Evidence(
        evidence_id=evidence_id or uuid4(),
        student_id=student_id,
        event_ids=tuple(event_ids),
        knowledge_point_ids=tuple(knowledge_point_ids),
        competency=competency,
        type=evidence_type,
        polarity=polarity,
        weight=weight,
        validity=dict(validity or {"independent": True}),
        confidence=confidence,
        status=status,
        algorithm=algorithm,
        created_at=created_at or datetime.now(UTC),
        weight_table_version=WEIGHT_TABLE_VERSION,
    )
