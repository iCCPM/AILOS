"""Evidence pipeline — propose/commit via TP-03 envelope + append-only store.

No bypass of learning_event. No Mastery writes in this module (T-P4).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.evidence.models import (
    Evidence,
    EvidenceError,
    EvidenceStatus,
    build_evidence,
)
from ailos_domain.evidence.state_machine import (
    assert_transition,
)
from ailos_domain.evidence.weights import EvidenceType, lookup_weight
from ailos_domain.knowledge.graph import KnowledgeGraph


class EvidencePipelineError(ValueError):
    """Pipeline validation or lifecycle failure."""


@dataclass
class EvidenceRegistry:
    """In-memory evidence by id. Source of truth remains the event log."""

    _by_id: dict[UUID, Evidence] = field(default_factory=dict)

    def put(self, evidence: Evidence) -> None:
        self._by_id[evidence.evidence_id] = evidence

    def get(self, evidence_id: UUID) -> Evidence | None:
        return self._by_id.get(evidence_id)

    def require(self, evidence_id: UUID) -> Evidence:
        row = self.get(evidence_id)
        if row is None:
            raise EvidencePipelineError(f"unknown evidence_id {evidence_id}")
        return row

    def all(self) -> tuple[Evidence, ...]:
        return tuple(self._by_id.values())


@dataclass
class EvidencePipeline:
    """Deterministic Evidence service. Weights from table; events via store only."""

    store: EventStore
    registry: EvidenceRegistry = field(default_factory=EvidenceRegistry)
    graph: KnowledgeGraph | None = None
    producer_context: str = "evidence"

    def propose(
        self,
        *,
        student_id: UUID,
        source_event_ids: tuple[UUID, ...] | list[UUID],
        knowledge_point_ids: tuple[str, ...] | list[str],
        competency: str,
        evidence_type: str,
        confidence: float,
        validity: Mapping[str, Any] | None = None,
        evidence_id: UUID | None = None,
        created_at: datetime | None = None,
        # Explicitly rejected: callers must not pass LLM-invented weights.
        weight: float | None = None,
    ) -> Evidence:
        if weight is not None:
            raise EvidencePipelineError(
                "weight must not be supplied by callers; "
                "lookup is deterministic from evidence-weights table"
            )
        # Validate type exists in table before build.
        lookup_weight(evidence_type)
        self._assert_knowledge_binding(knowledge_point_ids)
        if not source_event_ids:
            raise EvidencePipelineError("source_event_ids must be non-empty")
        for eid in source_event_ids:
            if self.store.get(eid) is None:
                raise EvidencePipelineError(
                    f"source event {eid} not in append-only store; "
                    "Evidence cannot bypass TP-03 event log"
                )

        evidence = build_evidence(
            student_id=student_id,
            event_ids=source_event_ids,
            knowledge_point_ids=knowledge_point_ids,
            competency=competency,
            evidence_type=evidence_type,
            confidence=confidence,
            validity=validity,
            evidence_id=evidence_id,
            created_at=created_at,
            status=EvidenceStatus.PROPOSED.value,
        )
        self._append_evidence_event(
            event_type="EvidenceCreated",
            evidence=evidence,
            causation_id=evidence.event_ids[0],
        )
        self.registry.put(evidence)
        return evidence

    def commit(self, evidence_id: UUID) -> Evidence:
        current = self.registry.require(evidence_id)
        assert_transition(current.status, EvidenceStatus.COMMITTED.value)
        updated = current.with_status(EvidenceStatus.COMMITTED.value)
        self._append_evidence_event(
            event_type="EvidenceCreated",
            evidence=updated,
            causation_id=None,
            extra_payload={"transition": "commit"},
        )
        self.registry.put(updated)
        # Intentionally no Mastery / mastery_competency mutation here (T-P4).
        return updated

    def reject(self, evidence_id: UUID) -> Evidence:
        current = self.registry.require(evidence_id)
        assert_transition(current.status, EvidenceStatus.REJECTED.value)
        updated = current.with_status(EvidenceStatus.REJECTED.value)
        self._append_evidence_event(
            event_type="EvidenceCreated",
            evidence=updated,
            extra_payload={"transition": "reject"},
        )
        self.registry.put(updated)
        return updated

    def dispute(self, evidence_id: UUID, *, reason: str) -> Evidence:
        current = self.registry.require(evidence_id)
        assert_transition(current.status, EvidenceStatus.DISPUTED.value)
        updated = current.with_status(EvidenceStatus.DISPUTED.value)
        self._append_evidence_event(
            event_type="EvidenceDisputed",
            evidence=updated,
            extra_payload={"reason": reason, "transition": "dispute"},
        )
        self.registry.put(updated)
        return updated

    def supersede(self, evidence_id: UUID) -> Evidence:
        current = self.registry.require(evidence_id)
        assert_transition(current.status, EvidenceStatus.SUPERSEDED.value)
        updated = current.with_status(EvidenceStatus.SUPERSEDED.value)
        self._append_evidence_event(
            event_type="EvidenceCreated",
            evidence=updated,
            extra_payload={"transition": "supersede"},
        )
        self.registry.put(updated)
        return updated

    def _assert_knowledge_binding(
        self, knowledge_point_ids: tuple[str, ...] | list[str]
    ) -> None:
        if self.graph is None:
            return
        for kp_id in knowledge_point_ids:
            node = self.graph.get_node(kp_id)
            if node is None:
                raise EvidenceError(
                    f"illegal knowledge binding: unknown knowledge_point_id {kp_id!r}"
                )
            if node.status != "published":
                raise EvidenceError(
                    f"illegal knowledge binding: knowledge_point_id {kp_id!r} "
                    f"status={node.status!r} (must be published)"
                )

    def _append_evidence_event(
        self,
        *,
        event_type: str,
        evidence: Evidence,
        causation_id: UUID | None = None,
        extra_payload: Mapping[str, Any] | None = None,
    ) -> EventEnvelope:
        payload: dict[str, Any] = {"evidence": evidence.to_dict()}
        if extra_payload:
            payload.update(dict(extra_payload))
        event = EventEnvelope.create(
            event_type=event_type,
            student_id=evidence.student_id,
            producer_context=self.producer_context,
            payload=payload,
            event_id=uuid4(),
            occurred_at=evidence.created_at
            if extra_payload is None
            else None,
            causation_id=causation_id,
            correlation_id=evidence.evidence_id,
        )
        self.store.append(event)
        return event


# Re-export for tests that assert TimeOnTask policy.
TIME_ON_TASK = EvidenceType.TIME_ON_TASK.value


def propose_time_on_task_is_zero_weight() -> float:
    """Rule pin: TimeOnTask weight is 0 and must not affect Mastery inputs."""
    return lookup_weight(TIME_ON_TASK)
