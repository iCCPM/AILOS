"""TP-22: Mistake OCR + variant + Examiner/Content Engine 同源选题."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ailos_domain.ai import (
    AICapability,
    AIOrchestrator,
    CapabilityAwareStubRouter,
    StubOcrTool,
)
from ailos_domain.content import ContentItemStore, ItemSelector, new_phase1_content_store
from ailos_domain.events import InMemoryEventStore
from ailos_domain.evidence import EvidencePipeline
from ailos_domain.fixtures import load_student_a
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.mistake import MistakeService, MistakeState
from ailos_domain.mistake.errors import MistakeError
from ailos_domain.tutor import ExaminerService

_T0 = datetime(2026, 8, 16, 14, 0, tzinfo=UTC)
_KP_FORMULA = "ALG-QUAD-L4-formula"
_KP_VIETA = "ALG-QUAD-L4-vieta"


def _svc(*, ocr_confidence: float = 0.9, empty_bank: bool = False):
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    pipe = EvidencePipeline(store=store, graph=graph)
    content_store = ContentItemStore() if empty_bank else new_phase1_content_store()
    selector = ItemSelector(store=content_store)
    router = CapabilityAwareStubRouter(
        responses={
            AICapability.GENERATING.value: {
                "draft_type": "variant_question",
                "content_body": "解方程 x² − 9 = 0，写出两根。",
                "knowledge_point_ids": [_KP_FORMULA],
            }
        }
    )
    orch = AIOrchestrator(
        store=store,
        graph=graph,
        model_router=router,
        ocr=StubOcrTool(
            text="求根公式分子漏负号",
            confidence=ocr_confidence,
            knowledge_point_ids=(_KP_FORMULA,),
        ),
    )
    svc = MistakeService(
        store=store,
        graph=graph,
        evidence=pipe,
        selector=selector,
        orch=orch,
        ocr=StubOcrTool(
            text="求根公式分子漏负号",
            confidence=ocr_confidence,
            knowledge_point_ids=(_KP_FORMULA,),
        ),
    )
    return svc, load_student_a(), selector, orch


def test_low_confidence_ocr_does_not_commit_ocr_done() -> None:
    """AC: 低置信不 commit — OCR stays Detected + Dispute."""
    svc, student, _, _ = _svc(ocr_confidence=0.2)
    m = svc.create(
        student=student,
        image_ref="blurry.jpg",
        occurred_at=_T0,
    )
    outcome = svc.run_ocr(m.mistake_id, student=student, occurred_at=_T0)
    assert outcome.disputed is True
    assert outcome.to_dict()["ocr_committed"] is False
    assert outcome.mistake.state is MistakeState.DETECTED
    assert outcome.mistake.dispute_reason == "ocr_confidence_below_threshold"
    assert outcome.mistake.ocr_text  # provisional text for review


def test_high_confidence_ocr_commits_ocr_done() -> None:
    svc, student, _, _ = _svc(ocr_confidence=0.91)
    m = svc.create(student=student, image_ref="clear.jpg", occurred_at=_T0)
    outcome = svc.run_ocr(m.mistake_id, student=student, occurred_at=_T0)
    assert outcome.disputed is False
    assert outcome.mistake.state is MistakeState.OCR_DONE
    assert outcome.mistake.ocr_text == "求根公式分子漏负号"


def test_examiner_and_variant_select_same_published_source() -> None:
    """AC: Examiner 与变式选题同源."""
    svc, student, selector, orch = _svc()
    examiner = ExaminerService(orch=orch, selector=selector)

    exam = examiner.select_or_draft(
        student_id=student.student_id,
        knowledge_point_ids=[_KP_FORMULA],
        competency="apply",
    )
    assert exam.source == "bank"
    assert exam.question is not None

    m = svc.create(student=student, image_ref="hw.jpg", occurred_at=_T0)
    svc.mark_ocr_done(m.mistake_id, student=student, ocr_text="x", occurred_at=_T0)
    svc.commit_classification(
        m.mistake_id,
        student=student,
        error_type="Calculation",
        kp_ids=[_KP_FORMULA],
        confidence=0.9,
        competency="apply",
        occurred_at=_T0,
    )
    m2, selection = svc.schedule_variant(
        m.mistake_id,
        student=student,
        occurred_at=_T0,
        competency="apply",
    )
    assert m2.state is MistakeState.VARIANT_SCHEDULED
    assert selection.source == "bank"
    assert selection.question is not None
    # Same published QuestionProjection id
    assert selection.question.id == exam.question.id
    assert selection.question.content_item_id == exam.question.content_item_id


def test_variant_falls_back_to_generating_park_when_bank_empty() -> None:
    svc, student, selector, orch = _svc(empty_bank=True)
    m = svc.create(student=student, occurred_at=_T0)
    svc.mark_ocr_done(m.mistake_id, student=student, ocr_text="x", occurred_at=_T0)
    svc.commit_classification(
        m.mistake_id,
        student=student,
        error_type="Calculation",
        kp_ids=[_KP_FORMULA],
        confidence=0.9,
        competency="apply",
        occurred_at=_T0,
    )
    m2, selection = svc.schedule_variant(
        m.mistake_id,
        student=student,
        occurred_at=_T0,
        competency="apply",
    )
    assert m2.state is MistakeState.VARIANT_SCHEDULED
    assert selection.source == "ai_draft"
    assert selection.draft is not None
    assert selection.question is None
    # Still not published into Content Engine
    assert selector.select(knowledge_point_ids=[_KP_FORMULA], competency="apply") is None


def test_low_classify_confidence_blocks_variant_schedule() -> None:
    svc, student, _, _ = _svc()
    m = svc.create(student=student, occurred_at=_T0)
    svc.mark_ocr_done(m.mistake_id, student=student, ocr_text="x", occurred_at=_T0)
    proposed = svc.propose_classification(
        m.mistake_id,
        student=student,
        error_type="Calculation",
        kp_ids=[_KP_FORMULA],
        confidence=0.4,
    )
    assert proposed.state is MistakeState.OCR_DONE
    assert proposed.dispute_reason == "classify_confidence_below_threshold"
    with pytest.raises(MistakeError, match="confidence|Dispute"):
        # cannot commit, and must not schedule
        svc.commit_classification(m.mistake_id, student=student)
