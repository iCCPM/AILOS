"""Assessment service — STATE_MACHINES §3 + EVENT_MODEL Assessment catalog.

Objective grading is rule-only (§1.1). Open items: AI propose → Disputed queue;
commit via TP-07 EvidencePipeline (§1.3). Evidence.validity.assessment_purpose
must be set for TP-11 Achieved linkage.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.assessment.errors import AssessmentError, AssessmentGradingError
from ailos_domain.assessment.grading import GradedAttempt, build_attempt
from ailos_domain.assessment.models import (
    Assessment,
    AssessmentItem,
    AssessmentPurpose,
    AssessmentRegistry,
    AssessmentState,
    QuestionAttempt,
    default_allowed_scaffold,
)
from ailos_domain.assessment.state_machine import assert_transition
from ailos_domain.emotion.behavior_bridge import (
    apply_behavior_from_upstream,
    signals_from_attempts,
)
from ailos_domain.emotion.service import EmotionService
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.evidence.models import Evidence
from ailos_domain.evidence.pipeline import EvidencePipeline
from ailos_domain.student import Student

# EVENT_MODEL §1 Assessment — do not invent names.
EVENT_ASSESSMENT_STARTED = "AssessmentStarted"
EVENT_ASSESSMENT_SUBMITTED = "AssessmentSubmitted"
EVENT_ASSESSMENT_COMPLETED = "AssessmentCompleted"

ASSESSMENT_EVENT_TYPES: frozenset[str] = frozenset(
    {
        EVENT_ASSESSMENT_STARTED,
        EVENT_ASSESSMENT_SUBMITTED,
        EVENT_ASSESSMENT_COMPLETED,
    }
)


@dataclass
class AssessmentService:
    """Deterministic Assessment writes. Evidence via TP-07 pipeline only."""

    store: EventStore
    evidence: EvidencePipeline
    registry: AssessmentRegistry = field(default_factory=AssessmentRegistry)
    emotion_service: EmotionService | None = None
    producer_context: str = "assessment"

    def create(
        self,
        *,
        student: Student,
        purpose: AssessmentPurpose | str,
        items: Sequence[AssessmentItem],
        allowed_scaffold: int | None = None,
        assessment_id: UUID | None = None,
        occurred_at: datetime | None = None,
    ) -> Assessment:
        """Create Assessment in Created (no catalog event until start)."""
        purpose_e = (
            purpose if isinstance(purpose, AssessmentPurpose) else AssessmentPurpose(purpose)
        )
        scaffold = (
            default_allowed_scaffold(purpose_e)
            if allowed_scaffold is None
            else allowed_scaffold
        )
        now = occurred_at or datetime.now(UTC)
        aid = assessment_id or uuid4()
        assessment = Assessment(
            assessment_id=aid,
            student_id=student.student_id,
            purpose=purpose_e,
            state=AssessmentState.CREATED,
            items=tuple(items),
            allowed_scaffold=scaffold,
            attempts=(),
            created_at=now,
            updated_at=now,
            last_event_id=uuid4(),
        )
        self.registry.put(assessment)
        return assessment

    def start(
        self,
        assessment_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
        attempt_snapshot: Mapping[str, Any] | None = None,
    ) -> Assessment:
        assessment = self._require_owned(assessment_id, student)
        extra: dict[str, Any] = {
            "purpose": assessment.purpose.value,
            "allowed_scaffold": assessment.allowed_scaffold,
            "items": [item.to_dict() for item in assessment.items],
        }
        if attempt_snapshot is not None:
            # Immutable student-visible Attempt Query fields (no answer/explanation).
            extra["attempt_snapshot"] = dict(attempt_snapshot)
        return self._transition(
            assessment,
            AssessmentState.STARTED,
            EVENT_ASSESSMENT_STARTED,
            occurred_at=occurred_at,
            extra_payload=extra,
        )

    def record_attempt(
        self,
        assessment_id: UUID,
        *,
        student: Student,
        item_id: str,
        response: str,
        hint_level: int = 0,
        elapsed_ms: int = 0,
        hybrid_proposed_correct: bool | None = None,
    ) -> tuple[Assessment, GradedAttempt]:
        """Record a graded attempt while Started (before submit)."""
        assessment = self._require_owned(assessment_id, student)
        if assessment.state is not AssessmentState.STARTED:
            raise AssessmentError(
                f"record_attempt requires Started, got {assessment.state.value}"
            )
        item = assessment.item_by_id(item_id)
        graded = build_attempt(
            item=item,
            response=response,
            hint_level=hint_level,
            purpose=assessment.purpose,
            allowed_scaffold=assessment.allowed_scaffold,
            elapsed_ms=elapsed_ms,
            hybrid_proposed_correct=hybrid_proposed_correct,
        )
        updated = Assessment(
            assessment_id=assessment.assessment_id,
            student_id=assessment.student_id,
            purpose=assessment.purpose,
            state=assessment.state,
            items=assessment.items,
            allowed_scaffold=assessment.allowed_scaffold,
            attempts=assessment.attempts + (graded.attempt,),
            created_at=assessment.created_at,
            updated_at=datetime.now(UTC),
            last_event_id=assessment.last_event_id,
            evidence_ids=assessment.evidence_ids,
            dispute_reason=assessment.dispute_reason,
        )
        self.registry.put(updated)
        # TP-20: 作答 → emotion-rule 自动写入（无 AI 直接写路径）
        behavior_eid = uuid4()
        apply_behavior_from_upstream(
            self.emotion_service,
            student.student_id,
            signals=signals_from_attempts(updated.attempts),
            behavior_event_ids=[behavior_eid],
        )
        return updated, graded

    def submit(
        self,
        assessment_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> Assessment:
        assessment = self._require_owned(assessment_id, student)
        if not assessment.attempts:
            raise AssessmentError("submit requires at least one attempt")
        return self._transition(
            assessment,
            AssessmentState.SUBMITTED,
            EVENT_ASSESSMENT_SUBMITTED,
            occurred_at=occurred_at,
            extra_payload={"attempt_count": len(assessment.attempts)},
        )

    def expire(
        self,
        assessment_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> Assessment:
        """Started → Expired (optional). No AssessmentExpired in EVENT_MODEL — state-only."""
        assessment = self._require_owned(assessment_id, student)
        assert_transition(assessment.state.value, AssessmentState.EXPIRED.value)
        now = occurred_at or datetime.now(UTC)
        updated = assessment.with_state(
            AssessmentState.EXPIRED,
            event_id=assessment.last_event_id,
            updated_at=now,
        )
        self.registry.put(updated)
        return updated

    def dispute(
        self,
        assessment_id: UUID,
        *,
        student: Student,
        reason: str,
        occurred_at: datetime | None = None,
    ) -> Assessment:
        """Submitted → Disputed (Hybrid re-review queue). EvidenceDisputed is separate."""
        assessment = self._require_owned(assessment_id, student)
        if not reason.strip():
            raise AssessmentError("dispute reason required")
        assert_transition(assessment.state.value, AssessmentState.DISPUTED.value)
        now = occurred_at or datetime.now(UTC)
        updated = assessment.with_state(
            AssessmentState.DISPUTED,
            event_id=assessment.last_event_id,
            updated_at=now,
            dispute_reason=reason.strip(),
        )
        self.registry.put(updated)
        return updated

    def evaluate(
        self,
        assessment_id: UUID,
        *,
        student: Student,
        commit_evidence: bool = True,
        confidence: float = 0.95,
        occurred_at: datetime | None = None,
    ) -> tuple[Assessment, tuple[Evidence, ...]]:
        """Submitted|Disputed → Evaluated; Evidence via TP-07 propose→commit.

        Rule-graded attempts may auto-commit. Hybrid (open) attempts stay
        ``proposed`` until ``commit_hybrid_attempt`` (DETERMINISTIC_AI_BOUNDARY §1.3).
        """
        assessment = self._require_owned(assessment_id, student)
        if assessment.state not in (
            AssessmentState.SUBMITTED,
            AssessmentState.DISPUTED,
        ):
            raise AssessmentError(
                f"evaluate requires Submitted or Disputed, got {assessment.state.value}"
            )
        if not assessment.attempts:
            raise AssessmentError("evaluate requires attempts")

        now = occurred_at or datetime.now(UTC)
        attempts = assessment.attempts
        completed = self._transition(
            assessment,
            AssessmentState.EVALUATED,
            EVENT_ASSESSMENT_COMPLETED,
            occurred_at=now,
            clear_dispute_reason=True,
            extra_payload={
                "purpose": assessment.purpose.value,
                "attempt_count": len(attempts),
            },
        )
        return self._materialize_evidence(
            completed,
            attempts=attempts,
            commit_evidence=commit_evidence,
            confidence=confidence,
            source_event_id=completed.last_event_id,
        )

    def commit_hybrid_attempt(
        self,
        assessment_id: UUID,
        *,
        student: Student,
        attempt_id: UUID,
        confidence: float = 0.9,
    ) -> Evidence:
        """Rule-service commit of a Hybrid (open) attempt after Disputed review."""
        assessment = self._require_owned(assessment_id, student)
        if assessment.state not in (
            AssessmentState.DISPUTED,
            AssessmentState.EVALUATED,
            AssessmentState.SUBMITTED,
        ):
            raise AssessmentError("hybrid commit requires Submitted/Disputed/Evaluated")
        attempt = next(
            (a for a in assessment.attempts if a.attempt_id == attempt_id), None
        )
        if attempt is None:
            raise AssessmentError(f"unknown attempt_id {attempt_id}")
        if attempt.grading_mode != "hybrid_proposed":
            raise AssessmentGradingError("attempt is not hybrid_proposed")
        if attempt.evidence_type is None:
            raise AssessmentGradingError("attempt missing evidence_type")
        item = assessment.item_by_id(attempt.item_id)
        source = assessment.last_event_id
        if self.store.get(source) is None:
            raise AssessmentError("assessment event missing from store")
        proposed = self.evidence.propose(
            student_id=student.student_id,
            source_event_ids=[source],
            knowledge_point_ids=list(item.knowledge_point_ids),
            competency=item.competency,
            evidence_type=attempt.evidence_type,
            confidence=confidence,
            validity=dict(attempt.validity_notes),
        )
        committed = self.evidence.commit(proposed.evidence_id)
        updated = assessment.with_state(
            assessment.state,
            event_id=assessment.last_event_id,
            evidence_ids=assessment.evidence_ids + (committed.evidence_id,),
        )
        self.registry.put(updated)
        return committed

    def dispute_evidence(self, evidence_id: UUID, *, reason: str) -> Evidence:
        """TP-07 EvidenceDisputed — freeze Hybrid proposal for re-review."""
        return self.evidence.dispute(evidence_id, reason=reason)

    def _materialize_evidence(
        self,
        assessment: Assessment,
        *,
        attempts: Sequence[QuestionAttempt],
        commit_evidence: bool,
        confidence: float,
        source_event_id: UUID,
    ) -> tuple[Assessment, tuple[Evidence, ...]]:
        evidences: list[Evidence] = []
        evidence_ids: list[UUID] = list(assessment.evidence_ids)
        for attempt in attempts:
            item = assessment.item_by_id(attempt.item_id)
            if attempt.evidence_type is None:
                raise AssessmentGradingError("attempt missing evidence_type")
            auto_commit = commit_evidence and attempt.grading_mode == "rule"
            proposed = self.evidence.propose(
                student_id=assessment.student_id,
                source_event_ids=[source_event_id],
                knowledge_point_ids=list(item.knowledge_point_ids),
                competency=item.competency,
                evidence_type=attempt.evidence_type,
                confidence=confidence,
                validity=dict(attempt.validity_notes),
            )
            if auto_commit:
                committed = self.evidence.commit(proposed.evidence_id)
                evidences.append(committed)
                evidence_ids.append(committed.evidence_id)
            else:
                evidences.append(proposed)
                evidence_ids.append(proposed.evidence_id)

        updated = assessment.with_state(
            AssessmentState.EVALUATED,
            event_id=assessment.last_event_id,
            evidence_ids=evidence_ids,
            clear_dispute_reason=True,
        )
        self.registry.put(updated)
        return updated, tuple(evidences)

    def _transition(
        self,
        assessment: Assessment,
        to_state: AssessmentState,
        event_type: str,
        *,
        occurred_at: datetime | None,
        extra_payload: Mapping[str, Any] | None = None,
        clear_dispute_reason: bool = False,
    ) -> Assessment:
        assert_transition(assessment.state.value, to_state.value)
        if event_type not in ASSESSMENT_EVENT_TYPES:
            raise AssessmentError(f"non-catalog event_type {event_type!r}")
        now = occurred_at or datetime.now(UTC)
        eid = uuid4()
        payload: dict[str, Any] = {
            "assessment_id": str(assessment.assessment_id),
            "from_state": assessment.state.value,
            "to_state": to_state.value,
            "purpose": assessment.purpose.value,
        }
        if extra_payload:
            payload.update(dict(extra_payload))
        event = EventEnvelope.create(
            event_type=event_type,
            student_id=assessment.student_id,
            producer_context=self.producer_context,
            payload=payload,
            event_id=eid,
            occurred_at=now,
        )
        self.store.append(event)
        updated = assessment.with_state(
            to_state,
            event_id=eid,
            updated_at=now,
            clear_dispute_reason=clear_dispute_reason,
        )
        self.registry.put(updated)
        return updated

    def _require_owned(self, assessment_id: UUID, student: Student) -> Assessment:
        assessment = self.registry.require(assessment_id)
        if assessment.student_id != student.student_id:
            raise AssessmentError("student_id mismatch")
        return assessment
