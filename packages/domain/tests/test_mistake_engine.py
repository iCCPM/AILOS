"""TP-17: Mistake state machine, Resolved gate (铁律 7), Recurring escalation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from ailos_domain.events import InMemoryEventStore
from ailos_domain.evidence import EvidencePipeline
from ailos_domain.fixtures import load_student_a
from ailos_domain.forgetting.adapter import (
    build_scheduler,
    memory_fields_from_card,
    new_card,
)
from ailos_domain.forgetting.models import ALGORITHM_FSRS, FsrsCardKey, FsrsMemoryState
from ailos_domain.forgetting.service import rating_from_evidence_type
from ailos_domain.knowledge import KnowledgePointStatus, load_sz_junior_math_graph
from ailos_domain.mistake import (
    ERROR_TYPES,
    EVENT_MISTAKE_CLASSIFIED,
    EVENT_MISTAKE_CREATED,
    EVENT_MISTAKE_REOPENED,
    EVENT_MISTAKE_RESOLVED,
    MISTAKE_EVENT_TYPES,
    RECURRING_WINDOW_DAYS,
    ErrorType,
    IllegalMistakeTransition,
    MistakeClassificationError,
    MistakeResolutionRejected,
    MistakeService,
    MistakeState,
    RootFamily,
    SpacedReassessmentSchedule,
    allowed_transitions,
    assert_careless_requires_l4,
    assert_transition,
    conceptual_diagnosis_plan_items,
    derive_root_family,
    parse_error_type,
    plan_has_conceptual_diagnosis,
)
from ailos_domain.time.schedule import ScheduleItemKind

_ALG_L4 = "ALG-QUAD-L4-formula"
_T0 = datetime(2026, 8, 16, 14, 0, tzinfo=UTC)


def _store_pipe():
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    pipe = EvidencePipeline(store=store, graph=graph)
    return store, pipe, graph


def _svc() -> tuple[MistakeService, object]:
    store, pipe, graph = _store_pipe()
    return MistakeService(store=store, graph=graph, evidence=pipe), load_student_a()


def _advance_to_classified(
    svc: MistakeService,
    student,
    *,
    error_type: str = "Calculation",
    kp_ids: tuple[str, ...] = (_ALG_L4,),
    confidence: float = 0.9,
    at: datetime = _T0,
):
    m = svc.create(student=student, occurred_at=at)
    m = svc.mark_ocr_done(m.mistake_id, student=student, ocr_text="x^2=4", occurred_at=at)
    m = svc.commit_classification(
        m.mistake_id,
        student=student,
        error_type=error_type,
        kp_ids=kp_ids,
        confidence=confidence,
        occurred_at=at,
    )
    return m


def _advance_to_reassessed(svc: MistakeService, student, **kw):
    m = _advance_to_classified(svc, student, **kw)
    m, _ = svc.schedule_variant(m.mistake_id, student=student, occurred_at=_T0)
    m = svc.mark_reassessed(m.mistake_id, student=student, occurred_at=_T0)
    return m


def _fsrs_state_with_due(
    *,
    student_id,
    kp_id: str,
    competency: str,
    due: datetime,
    graph,
) -> FsrsMemoryState:
    grain = "l4"
    key = FsrsCardKey(
        student_id=student_id,
        knowledge_point_id=kp_id,
        competency=competency,
        grain=grain,
    )
    card = new_card(due=due)
    scheduler = build_scheduler()
    fields = memory_fields_from_card(scheduler, card, last_rating=None)
    return FsrsMemoryState(
        key=key,
        stability_days=fields["stability_days"],
        difficulty=fields["difficulty"],
        retrievability=float(fields["retrievability"]),
        fsrs_due_at=fields["fsrs_due_at"],
        last_rating=None,
        last_review_at=fields["last_review_at"],
        algorithm_fsrs=ALGORITHM_FSRS,
        card_payload=fields["card_payload"],
    )


# --- STATE_MACHINES §4 table-driven -------------------------------------------

_SECTION4 = frozenset(
    {
        ("Detected", "OcrDone"),
        ("OcrDone", "Classified"),
        ("Classified", "VariantScheduled"),
        ("Classified", "Disputed"),
        ("Disputed", "Classified"),
        ("VariantScheduled", "Reassessed"),
        ("Reassessed", "Resolved"),
        ("Reassessed", "Recurring"),
        ("Recurring", "VariantScheduled"),
    }
)
# §7 MistakeReopened edge (Resolved → Recurring) — required by MISTAKE_ENGINE §7.
_REOPEN = frozenset({("Resolved", "Recurring")})
_ALL_STATES = tuple(s.value for s in MistakeState)
_LEGAL = sorted(allowed_transitions())
_ILLEGAL = sorted(
    {
        (frm, to)
        for frm in _ALL_STATES
        for to in _ALL_STATES
        if frm != to and (frm, to) not in allowed_transitions()
    }
)


@pytest.mark.parametrize("frm,to", _LEGAL, ids=[f"{a}->{b}" for a, b in _LEGAL])
def test_legal_mistake_transitions(frm: str, to: str) -> None:
    assert_transition(frm, to)


@pytest.mark.parametrize("frm,to", _ILLEGAL, ids=[f"{a}->{b}" for a, b in _ILLEGAL])
def test_illegal_mistake_transitions_raise(frm: str, to: str) -> None:
    with pytest.raises(IllegalMistakeTransition):
        assert_transition(frm, to)


def test_legal_illegal_cover_full_matrix() -> None:
    n = len(_ALL_STATES)
    assert len(_LEGAL) + len(_ILLEGAL) == n * (n - 1)


def test_section4_edges_are_legal() -> None:
    assert _SECTION4 <= allowed_transitions()
    assert _REOPEN <= allowed_transitions()


def test_event_catalog_names_are_canonical() -> None:
    assert MISTAKE_EVENT_TYPES == frozenset(
        {
            EVENT_MISTAKE_CREATED,
            EVENT_MISTAKE_CLASSIFIED,
            EVENT_MISTAKE_RESOLVED,
            EVENT_MISTAKE_REOPENED,
        }
    )
    assert "MistakeOcrDone" not in MISTAKE_EVENT_TYPES
    assert "MistakeDisputed" not in MISTAKE_EVENT_TYPES


# --- Taxonomy §2 --------------------------------------------------------------


def test_error_type_eight_value_table_is_sole_authority() -> None:
    assert ERROR_TYPES == frozenset(
        {
            "Knowledge",
            "Calculation",
            "Reading",
            "Careless",
            "Logic",
            "Method",
            "Expression",
            "Transfer",
        }
    )
    with pytest.raises(MistakeClassificationError):
        parse_error_type("Typo")
    with pytest.raises(MistakeClassificationError):
        parse_error_type("粗心")


def test_root_family_derivation_and_override_audit() -> None:
    assert derive_root_family(ErrorType.KNOWLEDGE) is RootFamily.CONCEPTUAL
    assert derive_root_family(ErrorType.CALCULATION) is RootFamily.CALCULATION
    assert derive_root_family(ErrorType.CARELESS) is RootFamily.READING
    assert derive_root_family(ErrorType.LOGIC) is RootFamily.STRATEGY
    assert derive_root_family(ErrorType.TRANSFER) is RootFamily.TRANSFER
    svc, student = _svc()
    m = svc.create(student=student, occurred_at=_T0)
    m = svc.mark_ocr_done(m.mistake_id, student=student, occurred_at=_T0)
    m = svc.commit_classification(
        m.mistake_id,
        student=student,
        error_type="Calculation",
        kp_ids=(_ALG_L4,),
        confidence=0.9,
        root_family_override="Conceptual",
        occurred_at=_T0,
    )
    assert m.root_family is RootFamily.CONCEPTUAL
    assert m.root_family_audit is not None
    assert m.root_family_audit.overridden is True
    assert m.root_family_audit.derived == "Calculation"


def test_careless_requires_l4_binding() -> None:
    with pytest.raises(MistakeClassificationError):
        assert_careless_requires_l4(ErrorType.CARELESS, has_l4_binding=False)
    assert_careless_requires_l4(ErrorType.CARELESS, has_l4_binding=True)
    svc, student = _svc()
    graph = svc.graph
    # Find an L2 published node if available
    l2_ids = [
        n.id
        for n in graph.nodes(level=2)
        if n.status == KnowledgePointStatus.PUBLISHED.value
    ]
    assert l2_ids, "fixture must expose published L2"
    m = svc.create(student=student, occurred_at=_T0)
    m = svc.mark_ocr_done(m.mistake_id, student=student, occurred_at=_T0)
    with pytest.raises(MistakeClassificationError, match="Careless"):
        svc.commit_classification(
            m.mistake_id,
            student=student,
            error_type="Careless",
            kp_ids=(l2_ids[0],),
            confidence=0.9,
            occurred_at=_T0,
        )


# --- T-P2 Classified gate -----------------------------------------------------


def test_classified_requires_published_knowledge_point() -> None:
    """§8: 未绑知识点不能 Classified commit."""
    svc, student = _svc()
    m = svc.create(student=student, occurred_at=_T0)
    m = svc.mark_ocr_done(m.mistake_id, student=student, occurred_at=_T0)
    with pytest.raises(MistakeClassificationError, match="KnowledgePoint"):
        svc.commit_classification(
            m.mistake_id,
            student=student,
            error_type="Knowledge",
            kp_ids=(),
            confidence=0.9,
            occurred_at=_T0,
        )
    with pytest.raises(MistakeClassificationError, match="unknown"):
        svc.commit_classification(
            m.mistake_id,
            student=student,
            error_type="Knowledge",
            kp_ids=("NOT-A-REAL-KP",),
            confidence=0.9,
            occurred_at=_T0,
        )


def test_hybrid_low_confidence_does_not_commit_classified() -> None:
    svc, student = _svc()
    m = svc.create(student=student, occurred_at=_T0)
    m = svc.mark_ocr_done(m.mistake_id, student=student, occurred_at=_T0)
    m = svc.propose_classification(
        m.mistake_id,
        student=student,
        error_type="Logic",
        kp_ids=(_ALG_L4,),
        confidence=0.4,
    )
    assert m.state is MistakeState.OCR_DONE
    assert m.pending_proposal is not None
    with pytest.raises(MistakeClassificationError, match="confidence"):
        svc.commit_classification(m.mistake_id, student=student, occurred_at=_T0)


def test_disputed_roundtrip_emits_classified_event() -> None:
    svc, student = _svc()
    m = _advance_to_classified(svc, student)
    m = svc.dispute_classification(
        m.mistake_id, student=student, reason="student_challenge", occurred_at=_T0
    )
    assert m.state is MistakeState.DISPUTED
    m = svc.commit_classification(
        m.mistake_id,
        student=student,
        error_type="Method",
        kp_ids=(_ALG_L4,),
        confidence=0.85,
        occurred_at=_T0,
    )
    assert m.state is MistakeState.CLASSIFIED
    assert m.error_type is ErrorType.METHOD
    types = [e.event_type for e in svc.store.list_all()]
    assert EVENT_MISTAKE_CLASSIFIED in types


# --- Resolved §6 + 铁律 7 -----------------------------------------------------


def test_bookmark_only_is_not_resolved() -> None:
    """AC: 仅收藏 ≠ Resolved."""
    svc, student = _svc()
    m = svc.create(student=student, bookmarked=True, occurred_at=_T0)
    m = svc.bookmark(m.mistake_id, student=student)
    assert m.bookmarked is True
    assert m.state is MistakeState.DETECTED
    with pytest.raises(Exception):
        svc.resolve(m.mistake_id, student=student)


def test_no_reassessment_cannot_resolve_iron_rule_7() -> None:
    """铁律 7 反向：未再评不得 Resolved."""
    svc, student = _svc()
    m = _advance_to_reassessed(svc, student)
    check = svc.check_resolution(m.mistake_id, student=student)
    assert check.may_resolve is False
    assert check.has_independent_variant is False
    assert check.has_spaced_reassessment is False
    with pytest.raises(MistakeResolutionRejected):
        svc.resolve(m.mistake_id, student=student)
    assert svc.registry.require(m.mistake_id).state is MistakeState.REASSESSED


def test_variant_correct_alone_insufficient_for_resolved() -> None:
    """Condition (a) alone — stay Reassessed."""
    svc, student = _svc()
    m = _advance_to_reassessed(svc, student)
    svc.record_variant_correct(
        m.mistake_id, student=student, hint_level=0, occurred_at=_T0
    )
    check = svc.check_resolution(m.mistake_id, student=student)
    assert check.has_independent_variant is True
    assert check.has_spaced_reassessment is False
    with pytest.raises(MistakeResolutionRejected):
        svc.resolve(m.mistake_id, student=student)


def test_scaffolded_variant_does_not_count_as_independent() -> None:
    svc, student = _svc()
    m = _advance_to_reassessed(svc, student)
    svc.record_variant_correct(
        m.mistake_id, student=student, hint_level=1, occurred_at=_T0
    )
    check = svc.check_resolution(m.mistake_id, student=student)
    assert check.has_independent_variant is False


def test_early_drill_before_due_not_spaced_correct_for_resolved() -> None:
    """§8: 复测未到期「再刷一张」不得冒充 SpacedCorrect → 不计条件 (b)."""
    svc, student = _svc()
    m = _advance_to_reassessed(svc, student)
    future_due = _T0 + timedelta(days=5)
    state = _fsrs_state_with_due(
        student_id=student.student_id,
        kp_id=_ALG_L4,
        competency="recall",
        due=future_due,
        graph=svc.graph,
    )
    sched = svc.enqueue_spaced_reassessment(
        m.mistake_id, student=student, fsrs_state=state
    )
    assert sched.fsrs_due_at == future_due
    # FSRS-driven due — not a fixed next-day constant.
    assert sched.fsrs_due_at != _T0 + timedelta(days=1)

    m2, ev, met = svc.record_spaced_reassessment(
        m.mistake_id,
        student=student,
        reviewed_at=_T0,  # before due
        is_correct=True,
        hint_level=0,
    )
    assert met is False
    assert ev is not None
    assert ev.validity["due_met"] is False
    # Even if caller forced SpacedCorrect label, gate still rejects via due_met.
    check = svc.check_resolution(m2.mistake_id, student=student)
    assert check.has_spaced_reassessment is False

    svc.record_variant_correct(
        m2.mistake_id, student=student, hint_level=0, occurred_at=_T0
    )
    with pytest.raises(MistakeResolutionRejected, match=r"\(b\)"):
        svc.resolve(m2.mistake_id, student=student)


def test_resolved_when_all_three_conditions_met() -> None:
    svc, student = _svc()
    m = _advance_to_reassessed(svc, student)
    svc.record_variant_correct(
        m.mistake_id, student=student, hint_level=0, occurred_at=_T0
    )
    past_due = _T0 - timedelta(hours=1)
    state = _fsrs_state_with_due(
        student_id=student.student_id,
        kp_id=_ALG_L4,
        competency="recall",
        due=past_due,
        graph=svc.graph,
    )
    svc.enqueue_spaced_reassessment(m.mistake_id, student=student, fsrs_state=state)
    m2, ev, met = svc.record_spaced_reassessment(
        m.mistake_id,
        student=student,
        reviewed_at=_T0,
        is_correct=True,
        hint_level=0,
    )
    assert met is True
    assert ev is not None
    assert ev.type == "SpacedCorrect"
    # TP-15 mapping: SpacedCorrect → Easy
    assert int(rating_from_evidence_type("SpacedCorrect")) == 4  # Easy

    resolved = svc.resolve(m2.mistake_id, student=student, occurred_at=_T0)
    assert resolved.state is MistakeState.RESOLVED
    assert resolved.resolved_at == _T0
    types = [e.event_type for e in svc.store.list_all()]
    assert EVENT_MISTAKE_RESOLVED in types
    assert EVENT_MISTAKE_CREATED in types


def test_spaced_schedule_uses_fsrs_due_not_fixed_tomorrow() -> None:
    svc, student = _svc()
    m = _advance_to_classified(svc, student)
    sched = svc.enqueue_spaced_reassessment(m.mistake_id, student=student)
    assert isinstance(sched, SpacedReassessmentSchedule)
    assert sched.algorithm_fsrs == ALGORITHM_FSRS
    assert sched.knowledge_point_id == _ALG_L4
    assert sched.competency == "recall"
    # Due is whatever FSRS card carries — never hard-coded +1 day in schedule module.
    assert sched.fsrs_due_at is not None


# --- Recurring §7 -------------------------------------------------------------


def test_recurring_escalation_within_14d_forces_concept_plan_items() -> None:
    """§8: Recurring 触发后计划含概念任务（ChainLearn/Reassess）。"""
    svc, student = _svc()
    m = _advance_to_reassessed(svc, student)
    svc.record_variant_correct(
        m.mistake_id, student=student, hint_level=0, occurred_at=_T0
    )
    past_due = _T0 - timedelta(hours=1)
    state = _fsrs_state_with_due(
        student_id=student.student_id,
        kp_id=_ALG_L4,
        competency="recall",
        due=past_due,
        graph=svc.graph,
    )
    svc.enqueue_spaced_reassessment(m.mistake_id, student=student, fsrs_state=state)
    svc.record_spaced_reassessment(
        m.mistake_id, student=student, reviewed_at=_T0, is_correct=True
    )
    resolved = svc.resolve(m.mistake_id, student=student, occurred_at=_T0)

    fail_at = _T0 + timedelta(days=3)
    assert fail_at - resolved.resolved_at <= timedelta(days=RECURRING_WINDOW_DAYS)
    m2, decision, plan_items = svc.reopen_as_recurring(
        resolved.mistake_id, student=student, failed_at=fail_at, occurred_at=fail_at
    )
    assert m2.state is MistakeState.RECURRING
    assert decision.escalate is True
    assert decision.force_conceptual_diagnosis is True
    # Surface was Calculation but force conceptual diagnosis anyway (§7).
    assert resolved.error_type is ErrorType.CALCULATION
    assert plan_has_conceptual_diagnosis(plan_items)
    kinds = {i.kind for i in plan_items}
    assert ScheduleItemKind.CHAIN_LEARN in kinds
    assert ScheduleItemKind.REASSESS in kinds
    types = [e.event_type for e in svc.store.list_all()]
    assert EVENT_MISTAKE_REOPENED in types


def test_consecutive_recurring_ge_2_emits_waste_repeat_error() -> None:
    svc, student = _svc()

    def _resolve_once(m_id, at: datetime):
        m = svc.registry.require(m_id)
        if m.state is MistakeState.RECURRING:
            svc.schedule_variant(m_id, student=student, occurred_at=at)
            svc.mark_reassessed(m_id, student=student, occurred_at=at)
        # clear prior evidence ids by recording fresh pair
        svc.record_variant_correct(m_id, student=student, hint_level=0, occurred_at=at)
        past_due = at - timedelta(hours=1)
        state = _fsrs_state_with_due(
            student_id=student.student_id,
            kp_id=_ALG_L4,
            competency="recall",
            due=past_due,
            graph=svc.graph,
        )
        svc.enqueue_spaced_reassessment(m_id, student=student, fsrs_state=state)
        svc.record_spaced_reassessment(
            m_id, student=student, reviewed_at=at, is_correct=True
        )
        return svc.resolve(m_id, student=student, occurred_at=at)

    m = _advance_to_reassessed(svc, student)
    r1 = _resolve_once(m.mistake_id, _T0)
    m2, d1, _ = svc.reopen_as_recurring(
        r1.mistake_id,
        student=student,
        failed_at=_T0 + timedelta(days=1),
        occurred_at=_T0 + timedelta(days=1),
    )
    assert d1.waste_repeat_error is None
    assert m2.recurring_count == 1

    r2 = _resolve_once(m2.mistake_id, _T0 + timedelta(days=2))
    m3, d2, items = svc.reopen_as_recurring(
        r2.mistake_id,
        student=student,
        failed_at=_T0 + timedelta(days=3),
        occurred_at=_T0 + timedelta(days=3),
    )
    assert m3.recurring_count == 2
    assert d2.waste_repeat_error is not None
    assert d2.waste_repeat_error.type == "RepeatError"
    assert d2.waste_repeat_error.forbid_homogeneous_drill is True
    assert plan_has_conceptual_diagnosis(items)


def test_conceptual_diagnosis_helper_matches_tp13_plan_item_shape() -> None:
    items = conceptual_diagnosis_plan_items(
        knowledge_point_id=_ALG_L4, mistake_id=uuid4()
    )
    assert plan_has_conceptual_diagnosis(items)
    for item in items:
        assert item.knowledge_point_ids == (_ALG_L4,)
