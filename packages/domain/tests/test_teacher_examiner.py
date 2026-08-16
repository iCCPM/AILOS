"""TP-19/22: Teacher + Examiner MVP — teaching never raises Mastery (T-P5).

Examiner reads Content Engine ``ItemSelector`` / published QuestionProjection.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from ailos_domain.ai import (
    EVENT_AI_PROPOSAL_COMMITTED,
    AICapability,
    AIOrchestrator,
    CapabilityAwareStubRouter,
    StubOcrTool,
    scan_ai_forbidden_imports,
)
from ailos_domain.content import ContentItemStore, ItemSelector, new_phase1_content_store
from ailos_domain.events import InMemoryEventStore, replay
from ailos_domain.evidence import EVIDENCE_WEIGHTS_V1, EvidenceType
from ailos_domain.fixtures import STUDENT_A_ID, load_student_a
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.mastery import initial_state, take_snapshot
from ailos_domain.tutor import (
    CompanionService,
    ExaminerService,
    TeacherService,
    scan_tutor_forbidden_imports,
)

_T0 = datetime(2026, 8, 16, 14, 0, tzinfo=UTC)
_KP_FORMULA = "ALG-QUAD-L4-formula"
_KP_VIETA = "ALG-QUAD-L4-vieta"
_KP_MISSING = "ALG-QUAD-L4-disc"  # published in graph but not in phase1 bank for apply


def _services(
    *,
    ocr_confidence: float = 0.9,
    selector: ItemSelector | None = None,
) -> tuple[TeacherService, ExaminerService, CompanionService, AIOrchestrator]:
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    router = CapabilityAwareStubRouter(
        responses={
            "dialogue": {
                "message": "判别式用来判断根的情况，我们先看符号别记反。",
                "knowledge_point_ids": [_KP_FORMULA],
            },
            AICapability.OCR_ANALYSIS.value: {
                "text": "板上写着求根公式讲解草稿",
                "confidence": ocr_confidence,
                "knowledge_point_ids": [_KP_FORMULA],
            },
            AICapability.GENERATING.value: {
                "draft_type": "variant_question",
                "content_body": "解方程 x²=9，写出两根。",
                "knowledge_point_ids": [_KP_MISSING],
            },
        }
    )
    orch = AIOrchestrator(
        store=store,
        graph=graph,
        model_router=router,
        ocr=StubOcrTool(
            text="板上写着求根公式讲解草稿",
            confidence=ocr_confidence,
            knowledge_point_ids=(_KP_FORMULA,),
        ),
        twin_version_in="twin:test-v1",
    )
    sel = selector if selector is not None else ItemSelector(store=new_phase1_content_store())
    return (
        TeacherService(orch=orch),
        ExaminerService(orch=orch, selector=sel),
        CompanionService(orch=orch),
        orch,
    )


def test_evidence_weight_table_has_no_teaching_types() -> None:
    """讲解类不得进入权重表（禁止为本 TP 新增）。"""
    forbidden = {
        "Teaching",
        "Lecture",
        "ExplanationContact",
        "TeachText",
        "AITeaching",
        "CompanionMessage",
    }
    assert forbidden.isdisjoint(EVIDENCE_WEIGHTS_V1)
    assert EvidenceType.TIME_ON_TASK.value in EVIDENCE_WEIGHTS_V1


def test_ac_teaching_does_not_raise_mastery() -> None:
    """AC: 讲解不升掌握 — any text/image teaching sequence leaves BKT identical."""
    graph = load_sz_junior_math_graph()
    student = load_student_a()
    base = initial_state(
        student_id=student.student_id,
        knowledge_point_id=_KP_FORMULA,
        graph=graph,
        updated_at=_T0,
    )
    snap0 = take_snapshot(base)

    for n in range(0, 6):
        teacher, _exam, _comp, orch = _services()
        state = base
        for i in range(n):
            text_out = teacher.teach_text(
                student_id=student.student_id,
                knowledge_point_ids=[_KP_FORMULA],
                topic=f"讲解求根公式-{i}",
                occurred_at=_T0,
                state_diff_snapshot_id=f"snap-{i}",
            )
            assert text_out.rejected is False
            assert text_out.to_dict()["mastery_touched"] is False
            assert text_out.to_dict()["evidence_created"] is False

            img = teacher.teach_from_image(
                student_id=student.student_id,
                image_ref=f"img-{i}",
                knowledge_point_ids=[_KP_FORMULA],
                occurred_at=_T0,
            )
            assert img.disputed is False
            assert img.rejected is False

        assert state.p_know == base.p_know == snap0.p_know
        assert state.observation_count == snap0.observation_count
        proj = replay(orch.store, student.student_id)
        assert "MasteryUpdated" not in proj.event_type_counts
        assert "EvidenceCommitted" not in proj.event_type_counts
        for ev in orch.store.list_all():
            assert ev.event_type != "MasteryUpdated"
            assert "evidence_type" not in (ev.payload or {}) or ev.payload.get(
                "evidence_type"
            ) not in EVIDENCE_WEIGHTS_V1


def test_image_teaching_low_confidence_disputes() -> None:
    teacher, _, _, orch = _services(ocr_confidence=0.2)
    out = teacher.teach_from_image(
        student_id=STUDENT_A_ID,
        image_ref="blurry.png",
        knowledge_point_ids=[_KP_FORMULA],
        occurred_at=_T0,
    )
    assert out.disputed is True
    assert out.rejected is True
    assert out.proposal_id is not None
    proposal = orch.proposals.require(out.proposal_id)
    with pytest.raises(Exception, match="Disputed|cannot commit"):
        orch.commit_proposal(
            proposal.proposal_id,
            domain_command_type="CommitOcrTeaching",
        )


def test_examiner_prefers_published_bank() -> None:
    _, examiner, _, orch = _services()
    out = examiner.select_or_draft(
        student_id=STUDENT_A_ID,
        knowledge_point_ids=[_KP_FORMULA],
        competency="apply",
    )
    assert out.source == "bank"
    assert out.question is not None
    assert out.question.status == "published"
    assert out.draft is None
    assert out.committed is False
    assert len(orch.store.list_all()) == 0  # no AI path


def test_examiner_ai_draft_parks_via_commit_not_published() -> None:
    empty = ItemSelector(store=ContentItemStore())
    _, examiner, _, orch = _services(selector=empty)
    out = examiner.select_or_draft(
        student_id=STUDENT_A_ID,
        knowledge_point_ids=[_KP_MISSING],
        competency="apply",
        occurred_at=_T0,
    )
    assert out.source == "ai_draft"
    assert out.question is None
    assert out.draft is not None
    assert out.draft.status == "pending_content_pipeline"
    assert out.committed is True
    assert out.proposal is not None
    assert out.proposal.counts_as_evidence is False
    assert any(e.event_type == EVENT_AI_PROPOSAL_COMMITTED for e in out.events)
    # Draft must not appear as published Content Engine item
    assert (
        examiner.selector.select(
            knowledge_point_ids=[_KP_MISSING], competency="apply"
        )
        is None
    )


def test_examiner_rejects_fictional_kp_in_ai_draft() -> None:
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    router = CapabilityAwareStubRouter(
        responses={
            AICapability.GENERATING.value: {
                "draft_type": "variant_question",
                "content_body": "bad",
                "knowledge_point_ids": ["FAKE-KP-NOPE"],
            }
        }
    )
    orch = AIOrchestrator(store=store, graph=graph, model_router=router)
    examiner = ExaminerService(
        orch=orch, selector=ItemSelector(store=ContentItemStore())
    )
    out = examiner.select_or_draft(
        student_id=STUDENT_A_ID,
        knowledge_point_ids=["FAKE-KP-NOPE"],
        competency="apply",
    )
    assert out.rejected is True
    assert out.committed is False


def test_companion_reply_no_mastery() -> None:
    _, _, companion, orch = _services()
    reply = companion.reply(
        student_id=STUDENT_A_ID,
        text="我有点累",
        occurred_at=_T0,
    )
    assert reply.rejected is False
    assert reply.to_dict()["mastery_touched"] is False
    assert "MasteryUpdated" not in {
        e.event_type for e in orch.store.list_all()
    }


def test_companion_passes_prior_turns_as_history() -> None:
    """AC: second companion turn includes prior user/assistant in prompt.history."""
    _, _, companion, orch = _services()
    first = companion.reply(
        student_id=STUDENT_A_ID,
        text="我叫小明",
        occurred_at=_T0,
    )
    assert first.rejected is False

    second = companion.reply(
        student_id=STUDENT_A_ID,
        text="我叫什么名字？",
        occurred_at=_T0,
    )
    assert second.rejected is False

    # Latest Companion interaction prompt must carry history from the first turn.
    created = [
        e
        for e in orch.store.list_for_student(STUDENT_A_ID)
        if e.event_type == "AIInteractionCreated"
    ]
    assert len(created) >= 2
    latest_prompt = created[-1].payload.get("prompt") or {}
    history = latest_prompt.get("history")
    assert isinstance(history, list)
    assert any(
        isinstance(t, dict)
        and t.get("role") == "user"
        and "小明" in str(t.get("content") or "")
        for t in history
    )
    assert any(
        isinstance(t, dict) and t.get("role") == "assistant" for t in history
    )


def test_assistant_visible_text_unwraps_json_message_layers() -> None:
    """Models sometimes emit / double-encode {"message": "..."} as the visible text."""
    from ailos_domain.tutor.models import assistant_visible_text, teaching_message_from_payload

    prose = "记住求根公式的关键是：x = [-b ± √(b² - 4ac)] / (2a)。"
    as_json = json.dumps({"message": prose}, ensure_ascii=False)
    assert assistant_visible_text(as_json) == prose
    assert teaching_message_from_payload({"message": as_json}) == prose
    double = json.dumps({"message": as_json}, ensure_ascii=False)
    assert assistant_visible_text(double) == prose
    assert assistant_visible_text({"message": prose}) == prose


def test_architecture_ai_and_tutor_forbid_domain_writers() -> None:
    assert scan_ai_forbidden_imports() == []
    assert scan_tutor_forbidden_imports() == []
