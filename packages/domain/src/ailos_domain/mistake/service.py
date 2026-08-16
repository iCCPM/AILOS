"""Mistake service — DOMAIN §2.11 + MISTAKE_ENGINE + EVENT_MODEL Mistake catalog.

TP-22: OCR adapter (Stub/Paddle), variant selection via Content Engine,
FSRS spaced retest (TP-08). AI proposes classification; rules commit (Hybrid).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.ai.orchestrator import AIOrchestrator
from ailos_domain.ai.ports import OcrTool
from ailos_domain.content.selector import ItemSelector
from ailos_domain.emotion.behavior_bridge import (
    apply_behavior_from_upstream,
    signals_from_mistake_created,
)
from ailos_domain.emotion.service import EmotionService
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import InMemoryEventStore
from ailos_domain.evidence.models import Evidence
from ailos_domain.evidence.pipeline import EvidencePipeline
from ailos_domain.evidence.weights import EvidenceType
from ailos_domain.forgetting.models import FsrsMemoryState
from ailos_domain.forgetting.service import rating_from_evidence_type
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import KnowledgePointStatus
from ailos_domain.mistake.errors import MistakeClassificationError, MistakeError
from ailos_domain.mistake.models import (
    Mistake,
    MistakeRegistry,
    MistakeState,
    RootFamilyAudit,
    new_mistake_id,
)
from ailos_domain.mistake.ocr import MistakeOcrOutcome, apply_mistake_ocr
from ailos_domain.mistake.recurring import (
    RecurringDecision,
    conceptual_diagnosis_plan_items,
    evaluate_recurring_escalation,
)
from ailos_domain.mistake.resolution import (
    ResolutionCheck,
    assert_may_resolve,
    evaluate_resolution,
    has_open_recurring_same_family,
)
from ailos_domain.mistake.schedule import (
    SpacedReassessmentSchedule,
    due_met,
    schedule_spaced_reassessment,
)
from ailos_domain.mistake.state_machine import assert_transition
from ailos_domain.mistake.taxonomy import (
    CLASSIFY_CONFIDENCE_THRESHOLD,
    ErrorType,
    RootFamily,
    assert_careless_requires_l4,
    parse_error_type,
    resolve_root_family,
)
from ailos_domain.mistake.variant import VariantSelection, select_variant_for_mistake
from ailos_domain.planning.models import PlanItem
from ailos_domain.student import Student

# EVENT_MODEL §1 Mistake — do not invent names.
EVENT_MISTAKE_CREATED = "MistakeCreated"
EVENT_MISTAKE_CLASSIFIED = "MistakeClassified"
EVENT_MISTAKE_RESOLVED = "MistakeResolved"
EVENT_MISTAKE_REOPENED = "MistakeReopened"

MISTAKE_EVENT_TYPES: frozenset[str] = frozenset(
    {
        EVENT_MISTAKE_CREATED,
        EVENT_MISTAKE_CLASSIFIED,
        EVENT_MISTAKE_RESOLVED,
        EVENT_MISTAKE_REOPENED,
    }
)


@dataclass
class MistakeService:
    """Deterministic Mistake writes. Evidence via TP-07; FSRS due via TP-08."""

    store: InMemoryEventStore
    graph: KnowledgeGraph
    evidence: EvidencePipeline | None = None
    registry: MistakeRegistry = field(default_factory=MistakeRegistry)
    emotion_service: EmotionService | None = None
    producer_context: str = "mistake"
    # TP-22: Content Engine published selector + optional AI orch for variants / OCR
    selector: ItemSelector | None = None
    orch: AIOrchestrator | None = None
    ocr: OcrTool | None = None
    # In-memory FSRS cards for mastery-verification schedules
    _fsrs_cards: dict[tuple[UUID, str, str], FsrsMemoryState] = field(
        default_factory=dict
    )
    _schedules: dict[UUID, SpacedReassessmentSchedule] = field(default_factory=dict)
    _evidences: dict[UUID, Evidence] = field(default_factory=dict)

    def create(
        self,
        *,
        student: Student,
        source_attempt_id: UUID | None = None,
        image_ref: str | None = None,
        mistake_id: UUID | None = None,
        occurred_at: datetime | None = None,
        bookmarked: bool = False,
    ) -> Mistake:
        """Detected + MistakeCreated. Bookmark alone never yields Resolved."""
        now = occurred_at or datetime.now(UTC)
        mid = mistake_id or new_mistake_id()
        eid = uuid4()
        mistake = Mistake(
            mistake_id=mid,
            student_id=student.student_id,
            state=MistakeState.DETECTED,
            created_at=now,
            updated_at=now,
            last_event_id=eid,
            source_attempt_id=source_attempt_id,
            image_ref=image_ref,
            bookmarked=bookmarked,
        )
        self._emit(
            EVENT_MISTAKE_CREATED,
            student_id=student.student_id,
            event_id=eid,
            occurred_at=now,
            payload={
                "mistake_id": str(mid),
                "from_state": None,
                "to_state": MistakeState.DETECTED.value,
                "bookmarked": bookmarked,
                "source_attempt_id": (
                    str(source_attempt_id) if source_attempt_id else None
                ),
            },
        )
        self.registry.put(mistake)
        # TP-20: 错题创建 → emotion-rule 自动写入
        apply_behavior_from_upstream(
            self.emotion_service,
            student.student_id,
            signals=signals_from_mistake_created(),
            behavior_event_ids=[eid],
        )
        return mistake

    def bookmark(self, mistake_id: UUID, *, student: Student) -> Mistake:
        """Favorite/collection flag — AC: 仅收藏 ≠ Resolved."""
        mistake = self._require_owned(mistake_id, student)
        updated = mistake.with_updates(bookmarked=True)
        self.registry.put(updated)
        return updated

    def mark_ocr_done(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        ocr_text: str | None = None,
        occurred_at: datetime | None = None,
    ) -> Mistake:
        """Detected → OcrDone (manual / already-validated text path)."""
        mistake = self._require_owned(mistake_id, student)
        assert_transition(mistake.state.value, MistakeState.OCR_DONE.value)
        now = occurred_at or datetime.now(UTC)
        updated = mistake.with_updates(
            state=MistakeState.OCR_DONE,
            updated_at=now,
            ocr_text=ocr_text,
            set_ocr_text=True,
            clear_dispute_reason=True,
        )
        self.registry.put(updated)
        return updated

    def run_ocr(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        image_ref: str | None = None,
        ocr: OcrTool | None = None,
        occurred_at: datetime | None = None,
    ) -> MistakeOcrOutcome:
        """TP-22: apply OcrTool; low confidence → Dispute (no OcrDone commit)."""
        mistake = self._require_owned(mistake_id, student)
        tool = ocr or self.ocr
        if tool is None:
            raise MistakeError("OcrTool required for run_ocr")
        outcome = apply_mistake_ocr(
            mistake=mistake,
            student=student,
            ocr=tool,
            image_ref=image_ref,
            occurred_at=occurred_at,
        )
        self.registry.put(outcome.mistake)
        return outcome

    def propose_classification(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        error_type: str,
        kp_ids: Sequence[str],
        confidence: float,
        root_family_override: str | None = None,
        misconception_note: str | None = None,
        competency: str = "recall",
    ) -> Mistake:
        """Hybrid: stash AI proposal. Low confidence → Disputed; never auto-commit."""
        mistake = self._require_owned(mistake_id, student)
        if mistake.state not in (MistakeState.OCR_DONE, MistakeState.DISPUTED):
            raise MistakeError(
                f"propose_classification requires OcrDone|Disputed, got {mistake.state.value}"
            )
        # Map into enum early so illegal AI labels never sit as committed types.
        et = parse_error_type(error_type)
        family, overridden = resolve_root_family(et, override=root_family_override)
        proposal = {
            "error_type": et.value,
            "kp_ids": list(kp_ids),
            "confidence": confidence,
            "root_family": family.value,
            "root_family_overridden": overridden,
            "misconception_note": misconception_note,
            "competency": competency,
        }
        if confidence < CLASSIFY_CONFIDENCE_THRESHOLD:
            if mistake.state is MistakeState.OCR_DONE:
                # Must Classified first? §3: low conf → Disputed. Path is
                # OcrDone → Classified is wrong; Classified → Disputed.
                # Hold proposal on OcrDone and move via a provisional Classified
                # is not allowed without KP. Keep on OcrDone with pending + flag.
                updated = mistake.with_updates(
                    pending_proposal=proposal,
                    classify_confidence=confidence,
                    dispute_reason="classify_confidence_below_threshold",
                )
                self.registry.put(updated)
                return updated
            updated = mistake.with_updates(
                pending_proposal=proposal,
                classify_confidence=confidence,
                dispute_reason="classify_confidence_below_threshold",
            )
            self.registry.put(updated)
            return updated
        updated = mistake.with_updates(
            pending_proposal=proposal,
            classify_confidence=confidence,
        )
        self.registry.put(updated)
        return updated

    def commit_classification(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        error_type: str | None = None,
        kp_ids: Sequence[str] | None = None,
        confidence: float | None = None,
        root_family_override: str | None = None,
        misconception_note: str | None = None,
        competency: str | None = None,
        occurred_at: datetime | None = None,
    ) -> Mistake:
        """Deterministic Classified commit (from OcrDone or Disputed→Classified).

        Requires published KnowledgePoint binding (T-P2 / §8).
        """
        mistake = self._require_owned(mistake_id, student)
        pending = dict(mistake.pending_proposal or {})
        et_raw = error_type or pending.get("error_type")
        ids = list(kp_ids) if kp_ids is not None else list(pending.get("kp_ids") or [])
        conf = (
            confidence
            if confidence is not None
            else float(pending.get("confidence", 1.0))
        )
        override = root_family_override
        if override is None and pending.get("root_family_overridden"):
            override = pending.get("root_family")
        note = (
            misconception_note
            if misconception_note is not None
            else pending.get("misconception_note")
        )
        comp = competency or pending.get("competency") or mistake.competency

        if et_raw is None:
            raise MistakeClassificationError("error_type required for Classified commit")
        et = parse_error_type(str(et_raw))
        if not ids:
            raise MistakeClassificationError(
                "Classified requires published KnowledgePoint binding (T-P2)"
            )
        self._assert_published_kps(ids)
        has_l4 = self._has_l4(ids)
        assert_careless_requires_l4(et, has_l4_binding=has_l4)
        incomplete = not has_l4
        from ailos_domain.mistake.taxonomy import derive_root_family

        family, overridden = resolve_root_family(et, override=override)
        derived_family = derive_root_family(et)
        audit = RootFamilyAudit(
            derived=derived_family.value,
            committed=family.value,
            overridden=overridden,
            note="ai_or_student_override" if overridden else None,
        )
        if conf < CLASSIFY_CONFIDENCE_THRESHOLD:
            raise MistakeClassificationError(
                f"confidence {conf} < {CLASSIFY_CONFIDENCE_THRESHOLD}; "
                "route to Disputed, do not commit Classified"
            )

        now = occurred_at or datetime.now(UTC)
        if mistake.state is MistakeState.DISPUTED:
            assert_transition(mistake.state.value, MistakeState.CLASSIFIED.value)
            note_s = None if note is None else str(note)
            return self._emit_classified(
                mistake,
                error_type=et,
                root_family=family,
                kp_ids=ids,
                incomplete_tag=incomplete,
                misconception_note=note_s,
                confidence=conf,
                audit=audit,
                competency=str(comp),
                occurred_at=now,
                clear_dispute=True,
            )
        if mistake.state is MistakeState.OCR_DONE:
            assert_transition(mistake.state.value, MistakeState.CLASSIFIED.value)
            note_s = None if note is None else str(note)
            return self._emit_classified(
                mistake,
                error_type=et,
                root_family=family,
                kp_ids=ids,
                incomplete_tag=incomplete,
                misconception_note=note_s,
                confidence=conf,
                audit=audit,
                competency=str(comp),
                occurred_at=now,
            )
        raise MistakeError(
            f"commit_classification requires OcrDone|Disputed, got {mistake.state.value}"
        )

    def dispute_classification(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        reason: str,
        occurred_at: datetime | None = None,
    ) -> Mistake:
        """Classified → Disputed (Hybrid re-review). State-only; no invented event."""
        mistake = self._require_owned(mistake_id, student)
        if not reason.strip():
            raise MistakeError("dispute reason required")
        assert_transition(mistake.state.value, MistakeState.DISPUTED.value)
        now = occurred_at or datetime.now(UTC)
        updated = mistake.with_updates(
            state=MistakeState.DISPUTED,
            updated_at=now,
            dispute_reason=reason.strip(),
        )
        self.registry.put(updated)
        return updated

    def schedule_variant(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
        selector: ItemSelector | None = None,
        orch: AIOrchestrator | None = None,
        exclude_question_ids: Sequence[UUID] | None = None,
        competency: str | None = None,
    ) -> tuple[Mistake, VariantSelection]:
        """Classified|Recurring → VariantScheduled via Content Engine / Generating.

        Published QuestionProjection is the only bank source (same as Examiner).
        AI drafts park via TP-18 commit; never auto-publish.
        """
        mistake = self._require_owned(mistake_id, student)
        if mistake.classify_confidence is not None and (
            mistake.classify_confidence < CLASSIFY_CONFIDENCE_THRESHOLD
        ):
            raise MistakeError(
                "low classify confidence: Dispute path — do not schedule variant"
            )
        sel = selector or self.selector
        selection: VariantSelection
        if sel is None:
            # Lifecycle-only path (no Content Engine wired) — state bit only.
            selection = VariantSelection(
                source="bank",
                question=None,
                draft=None,
                events=(),
                reason="selector_omitted_state_only",
            )
        else:
            selection = select_variant_for_mistake(
                mistake=mistake,
                selector=sel,
                orch=orch or self.orch,
                competency=competency,
                exclude_question_ids=exclude_question_ids,
                occurred_at=occurred_at,
            )
            if selection.rejected:
                raise MistakeError(
                    selection.reason or "variant selection rejected"
                )
        assert_transition(mistake.state.value, MistakeState.VARIANT_SCHEDULED.value)
        now = occurred_at or datetime.now(UTC)
        variant_qid = selection.question.id if selection.question else None
        updated = mistake.with_updates(
            state=MistakeState.VARIANT_SCHEDULED,
            updated_at=now,
            variant_question_id=variant_qid,
            set_variant_question_id=bool(variant_qid is not None),
        )
        self.registry.put(updated)
        return updated, selection

    def enqueue_spaced_reassessment(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        fsrs_state: FsrsMemoryState | None = None,
    ) -> SpacedReassessmentSchedule:
        """§5: attach mastery-verification card; due from FSRS only."""
        mistake = self._require_owned(mistake_id, student)
        if mistake.primary_l4_id is None:
            raise MistakeError("spaced reassessment requires L4")
        key = (mistake.student_id, mistake.primary_l4_id, mistake.competency)
        existing = fsrs_state or self._fsrs_cards.get(key)
        schedule, state = schedule_spaced_reassessment(
            mistake, graph=self.graph, fsrs_state=existing
        )
        self._fsrs_cards[key] = state
        self._schedules[mistake.mistake_id] = schedule
        return schedule

    def record_variant_correct(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        hint_level: int = 0,
        confidence: float = 0.95,
        occurred_at: datetime | None = None,
    ) -> tuple[Mistake, Evidence]:
        """Commit VariantCorrect evidence (condition a needs hint_level=0)."""
        mistake = self._require_owned(mistake_id, student)
        if self.evidence is None:
            raise MistakeError("EvidencePipeline required")
        if mistake.primary_l4_id is None:
            raise MistakeError("variant evidence requires KP binding")
        now = occurred_at or datetime.now(UTC)
        source = mistake.last_event_id
        proposed = self.evidence.propose(
            student_id=student.student_id,
            source_event_ids=[source],
            knowledge_point_ids=list(mistake.kp_ids),
            competency=mistake.competency,
            evidence_type=EvidenceType.VARIANT_CORRECT.value,
            confidence=confidence,
            validity={
                "hint_level": hint_level,
                "mistake_id": str(mistake.mistake_id),
                "mastery_verification_review": False,
            },
            created_at=now,
        )
        committed = self.evidence.commit(proposed.evidence_id)
        self._evidences[committed.evidence_id] = committed
        updated = mistake.with_updates(
            evidence_ids=mistake.evidence_ids + (committed.evidence_id,),
            updated_at=now,
        )
        self.registry.put(updated)
        return updated, committed

    def record_spaced_reassessment(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        reviewed_at: datetime,
        is_correct: bool,
        hint_level: int = 0,
        confidence: float = 0.95,
        evidence_type: str | None = None,
    ) -> tuple[Mistake, Evidence | None, bool]:
        """Record mastery-verification review against FSRS due (§5 / §8).

        Returns (mistake, evidence|None, counts_for_resolved_b).
        Early drill before due is stored but due_met=False → not condition (b).
        """
        mistake = self._require_owned(mistake_id, student)
        if self.evidence is None:
            raise MistakeError("EvidencePipeline required")
        schedule = self._schedules.get(mistake.mistake_id)
        if schedule is None:
            schedule = self.enqueue_spaced_reassessment(mistake_id, student=student)
        met = due_met(fsrs_due_at=schedule.fsrs_due_at, reviewed_at=reviewed_at)
        if not is_correct:
            return mistake, None, False

        # Choose evidence type: SpacedCorrect only when due met; else IndependentCorrect
        # so early drill cannot impersonate spaced success for Resolved (b).
        if evidence_type is None:
            if met and hint_level == 0:
                etype = EvidenceType.SPACED_CORRECT.value
            elif hint_level == 0:
                etype = EvidenceType.INDEPENDENT_CORRECT.value
            else:
                etype = EvidenceType.SCAFFOLDED_CORRECT.value
        else:
            etype = evidence_type

        rating = int(rating_from_evidence_type(etype))
        proposed = self.evidence.propose(
            student_id=student.student_id,
            source_event_ids=[mistake.last_event_id],
            knowledge_point_ids=list(mistake.kp_ids),
            competency=mistake.competency,
            evidence_type=etype,
            confidence=confidence,
            validity={
                "hint_level": hint_level,
                "mistake_id": str(mistake.mistake_id),
                "mastery_verification_review": True,
                "fsrs_due_at": schedule.fsrs_due_at.isoformat(),
                "reviewed_at": reviewed_at.isoformat(),
                "due_met": met,
                "fsrs_rating": rating,
            },
            created_at=reviewed_at,
        )
        committed = self.evidence.commit(proposed.evidence_id)
        self._evidences[committed.evidence_id] = committed
        updated = mistake.with_updates(
            evidence_ids=mistake.evidence_ids + (committed.evidence_id,),
            updated_at=reviewed_at,
        )
        self.registry.put(updated)
        return updated, committed, met

    def mark_reassessed(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> Mistake:
        """VariantScheduled → Reassessed."""
        mistake = self._require_owned(mistake_id, student)
        assert_transition(mistake.state.value, MistakeState.REASSESSED.value)
        now = occurred_at or datetime.now(UTC)
        updated = mistake.with_updates(
            state=MistakeState.REASSESSED,
            updated_at=now,
        )
        self.registry.put(updated)
        return updated

    def check_resolution(
        self,
        mistake_id: UUID,
        *,
        student: Student,
    ) -> ResolutionCheck:
        mistake = self._require_owned(mistake_id, student)
        evidences = self._evidences_for(mistake)
        open_rec = False
        if mistake.root_family is not None and mistake.primary_l4_id is not None:
            open_rec = has_open_recurring_same_family(
                self.registry.all(),
                student_id=student.student_id,
                l4_id=mistake.primary_l4_id,
                root_family=mistake.root_family,
                exclude_mistake_id=mistake.mistake_id,
            ) or (mistake.open_recurring and mistake.state is MistakeState.RECURRING)
        return evaluate_resolution(
            mistake, evidences, open_recurring_same_family=open_rec
        )

    def resolve(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> Mistake:
        """Reassessed → Resolved only when §6 (a)(b)(c) hold. 铁律 7."""
        mistake = self._require_owned(mistake_id, student)
        if mistake.state is not MistakeState.REASSESSED:
            raise MistakeError(
                f"resolve requires Reassessed, got {mistake.state.value}"
            )
        check = self.check_resolution(mistake_id, student=student)
        assert_may_resolve(check)
        now = occurred_at or datetime.now(UTC)
        assert_transition(mistake.state.value, MistakeState.RESOLVED.value)
        eid = uuid4()
        self._emit(
            EVENT_MISTAKE_RESOLVED,
            student_id=student.student_id,
            event_id=eid,
            occurred_at=now,
            payload={
                "mistake_id": str(mistake.mistake_id),
                "from_state": mistake.state.value,
                "to_state": MistakeState.RESOLVED.value,
                "error_type": mistake.error_type.value if mistake.error_type else None,
                "root_family": (
                    mistake.root_family.value if mistake.root_family else None
                ),
                "kp_ids": list(mistake.kp_ids),
                "resolution": {
                    "has_independent_variant": check.has_independent_variant,
                    "has_spaced_reassessment": check.has_spaced_reassessment,
                    "no_open_recurring": check.no_open_recurring,
                },
            },
        )
        updated = mistake.with_updates(
            state=MistakeState.RESOLVED,
            event_id=eid,
            updated_at=now,
            resolved_at=now,
            set_resolved_at=True,
            open_recurring=False,
        )
        self.registry.put(updated)
        return updated

    def reopen_as_recurring(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        failed_at: datetime | None = None,
        occurred_at: datetime | None = None,
    ) -> tuple[Mistake, RecurringDecision, tuple[PlanItem, ...]]:
        """§7: Resolved (or Reassessed) → Recurring + concept plan items.

        Emits MistakeReopened. Consecutive Recurring ≥ 2 → Waste.RepeatError mark.
        """
        mistake = self._require_owned(mistake_id, student)
        now = occurred_at or failed_at or datetime.now(UTC)
        fail_ts = failed_at or now

        if mistake.state is MistakeState.RESOLVED:
            decision = evaluate_recurring_escalation(mistake, failed_at=fail_ts)
            if not decision.escalate:
                raise MistakeError(
                    "Recurring escalation requires Resolved failure within "
                    f"{decision.window_days}d window"
                )
        elif mistake.state is MistakeState.REASSESSED:
            # §4 direct edge Reassessed → Recurring (open pattern / fail path).
            decision = RecurringDecision(
                escalate=True,
                within_window=True,
                window_days=14,
                prior_resolved_at=mistake.resolved_at,
                recurring_count_after=mistake.recurring_count + 1,
                force_conceptual_diagnosis=True,
                waste_repeat_error=None,
            )
        else:
            raise MistakeError(
                f"reopen_as_recurring requires Resolved|Reassessed, got {mistake.state.value}"
            )

        assert_transition(mistake.state.value, MistakeState.RECURRING.value)
        eid = uuid4()
        count = decision.recurring_count_after
        self._emit(
            EVENT_MISTAKE_REOPENED,
            student_id=student.student_id,
            event_id=eid,
            occurred_at=now,
            payload={
                "mistake_id": str(mistake.mistake_id),
                "from_state": mistake.state.value,
                "to_state": MistakeState.RECURRING.value,
                "recurring_count": count,
                "force_conceptual_diagnosis": decision.force_conceptual_diagnosis,
                "waste_repeat_error": (
                    decision.waste_repeat_error.to_dict()
                    if decision.waste_repeat_error
                    else None
                ),
                "root_family": (
                    mistake.root_family.value if mistake.root_family else None
                ),
                "kp_ids": list(mistake.kp_ids),
            },
        )
        updated = mistake.with_updates(
            state=MistakeState.RECURRING,
            event_id=eid,
            updated_at=now,
            recurring_count=count,
            open_recurring=True,
            resolved_at=None,
            set_resolved_at=True,
        )
        self.registry.put(updated)
        plan_items: tuple[PlanItem, ...] = ()
        if decision.force_conceptual_diagnosis and updated.primary_l4_id is not None:
            plan_items = conceptual_diagnosis_plan_items(
                knowledge_point_id=updated.primary_l4_id,
                mistake_id=updated.mistake_id,
            )
        return updated, decision, plan_items

    def try_resolve_or_stay(
        self,
        mistake_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> Mistake:
        """If §6 met → Resolved; else remain Reassessed (never silent Resolved)."""
        check = self.check_resolution(mistake_id, student=student)
        if check.may_resolve:
            return self.resolve(mistake_id, student=student, occurred_at=occurred_at)
        mistake = self._require_owned(mistake_id, student)
        if mistake.state is MistakeState.VARIANT_SCHEDULED:
            return self.mark_reassessed(
                mistake_id, student=student, occurred_at=occurred_at
            )
        return mistake

    # --- internals -----------------------------------------------------------

    def _emit_classified(
        self,
        mistake: Mistake,
        *,
        error_type: ErrorType,
        root_family: RootFamily,
        kp_ids: Sequence[str],
        incomplete_tag: bool,
        misconception_note: str | None,
        confidence: float,
        audit: RootFamilyAudit,
        competency: str,
        occurred_at: datetime,
        clear_dispute: bool = False,
    ) -> Mistake:
        eid = uuid4()
        self._emit(
            EVENT_MISTAKE_CLASSIFIED,
            student_id=mistake.student_id,
            event_id=eid,
            occurred_at=occurred_at,
            payload={
                "mistake_id": str(mistake.mistake_id),
                "from_state": mistake.state.value,
                "to_state": MistakeState.CLASSIFIED.value,
                "error_type": error_type.value,
                "root_family": root_family.value,
                "root_family_audit": audit.to_dict(),
                "kp_ids": list(kp_ids),
                "incomplete_tag": incomplete_tag,
                "confidence": confidence,
            },
        )
        updated = mistake.with_updates(
            state=MistakeState.CLASSIFIED,
            event_id=eid,
            updated_at=occurred_at,
            error_type=error_type,
            root_family=root_family,
            kp_ids=kp_ids,
            incomplete_tag=incomplete_tag,
            misconception_note=misconception_note,
            classify_confidence=confidence,
            root_family_audit=audit,
            competency=competency,
            clear_pending_proposal=True,
            clear_dispute_reason=clear_dispute,
        )
        self.registry.put(updated)
        return updated

    def _assert_published_kps(self, kp_ids: Sequence[str]) -> None:
        for kid in kp_ids:
            node = self.graph.get_node(kid)
            if node is None:
                raise MistakeClassificationError(
                    f"unknown knowledge_point_id {kid!r}; Classified commit refused"
                )
            if node.status != KnowledgePointStatus.PUBLISHED.value:
                raise MistakeClassificationError(
                    f"knowledge_point {kid!r} status={node.status!r}; "
                    "Classified requires published (T-P2)"
                )

    def _has_l4(self, kp_ids: Sequence[str]) -> bool:
        for kid in kp_ids:
            node = self.graph.get_node(kid)
            if node is not None and node.level == 4:
                return True
        return False

    def _evidences_for(self, mistake: Mistake) -> list[Evidence]:
        out: list[Evidence] = []
        for eid in mistake.evidence_ids:
            ev = self._evidences.get(eid)
            if ev is None and self.evidence is not None:
                ev = self.evidence.registry.get(eid)
            if ev is not None:
                out.append(ev)
        return out

    def _emit(
        self,
        event_type: str,
        *,
        student_id: UUID,
        event_id: UUID,
        occurred_at: datetime,
        payload: Mapping[str, Any],
    ) -> EventEnvelope:
        if event_type not in MISTAKE_EVENT_TYPES:
            raise MistakeError(f"non-catalog event_type {event_type!r}")
        event = EventEnvelope.create(
            event_type=event_type,
            student_id=student_id,
            producer_context=self.producer_context,
            payload=dict(payload),
            event_id=event_id,
            occurred_at=occurred_at,
        )
        self.store.append(event)
        return event

    def _require_owned(self, mistake_id: UUID, student: Student) -> Mistake:
        mistake = self.registry.require(mistake_id)
        if mistake.student_id != student.student_id:
            raise MistakeError("student_id mismatch")
        return mistake
