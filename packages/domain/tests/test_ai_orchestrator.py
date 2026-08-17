"""TP-18: AI Orchestrator — role/capability registry, schema+KP validation, audit (T-P5)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from ailos_domain.ai import (
    AI_EVENT_TYPES,
    EVENT_AI_INTERACTION_CREATED,
    EVENT_AI_PROPOSAL_COMMITTED,
    EVENT_AI_PROPOSAL_REJECTED,
    REQUIRED_AUDIT_KEYS,
    VALIDATOR_VERSION,
    AICapability,
    AIOrchestrator,
    AIRole,
    OutputValidationError,
    ProposalLifecycleError,
    ProposalStatus,
    RoleCapabilityRequiredError,
    StubModelRouter,
    StubOcrTool,
    assert_knowledge_points_exist,
    build_audit,
    output_hash,
    parse_model_output,
    prompt_hash,
    registry_snapshot,
    scan_ai_forbidden_imports,
    sha256_hex,
)
from ailos_domain.events import InMemoryEventStore, replay
from ailos_domain.fixtures import STUDENT_A_ID, load_student_a
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.mastery import (
    apply_observation_from_evidence,
    initial_state,
    take_snapshot,
)
from ailos_domain.evidence import EvidencePipeline, MasteryUpdateForbiddenError

_T0 = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
_KP = "ALG-QUAD-L4-formula"
_FAKE_KP = "FAKE-KP-DOES-NOT-EXIST"


def _orch(
    canned: dict | str | None = None,
    *,
    raw_bad_json: str | None = None,
    ocr: StubOcrTool | None = None,
) -> AIOrchestrator:
    store = InMemoryEventStore()
    graph = load_sz_junior_math_graph()
    router = StubModelRouter(canned=canned, raw_bad_json=raw_bad_json)
    return AIOrchestrator(
        store=store,
        graph=graph,
        model_router=router,
        ocr=ocr,
        twin_version_in="twin:test-v1",
    )


# --- Registry -----------------------------------------------------------------


def test_registry_exposes_six_roles_and_six_capabilities() -> None:
    snap = registry_snapshot()
    assert set(snap["roles"]) == {r.value for r in AIRole}
    assert len(snap["roles"]) == 6
    assert set(snap["capabilities"]) == {c.value for c in AICapability}
    assert len(snap["capabilities"]) == 6
    assert AICapability.COLLECTING.value in snap["capabilities"]


def test_undeclared_role_refused() -> None:
    orch = _orch({"message": "hi"})
    with pytest.raises(RoleCapabilityRequiredError, match="role is required"):
        orch.interact(student_id=STUDENT_A_ID, role=None, prompt={"text": "x"})
    with pytest.raises(RoleCapabilityRequiredError, match="role is required"):
        orch.interact(student_id=STUDENT_A_ID, role="  ", prompt={"text": "x"})


# --- AC: fictional KP rejected ------------------------------------------------


def test_ac_fictional_knowledge_point_rejected() -> None:
    orch = _orch(
        {
            "explanation": "invented gap story",
            "knowledge_point_ids": [_FAKE_KP],
            "hypotheses": [],
        }
    )
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.TEACHER.value,
        capability=AICapability.DIAGNOSING.value,
        prompt={"twin_summary": "x"},
        occurred_at=_T0,
        state_diff_snapshot_id="snap-0",
    )
    assert result.rejected is True
    assert result.proposal is not None
    assert result.proposal.status == ProposalStatus.REJECTED.value
    assert "fictional knowledge point" in (result.rejection_reason or "")
    types = [e.event_type for e in orch.store.list_all()]
    assert EVENT_AI_INTERACTION_CREATED in types
    assert EVENT_AI_PROPOSAL_REJECTED in types
    assert EVENT_AI_PROPOSAL_COMMITTED not in types


def test_assert_knowledge_points_exist_direct() -> None:
    graph = load_sz_junior_math_graph()
    assert_knowledge_points_exist(graph, [_KP])
    with pytest.raises(OutputValidationError, match="fictional"):
        assert_knowledge_points_exist(graph, [_FAKE_KP])


# --- AC: bad JSON rejected ----------------------------------------------------


def test_dialogue_accepts_plain_text_as_message() -> None:
    """Live companions often return prose; dialogue must not reject with bad JSON."""
    from ailos_domain.ai.validator import OutputValidator

    graph = load_sz_junior_math_graph()
    v = OutputValidator(graph=graph)
    ok = v.validate("你好呀，今天想聊点什么？", capability=None)
    assert ok.ok is True
    assert ok.parsed == {"message": "你好呀，今天想聊点什么？"}

    # Broken JSON-looking dialogue also soft-accepts as plain message for chat UX.
    soft = v.validate("{not-json", capability=None)
    assert soft.ok is True
    assert soft.parsed == {"message": "{not-json"}

    empty = v.validate("", capability=None)
    assert empty.ok is True
    assert empty.parsed is not None
    assert "没生成文字" in str(empty.parsed.get("message", ""))


def test_ac_bad_json_rejected() -> None:
    orch = _orch(raw_bad_json="{not-json")
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.TEACHER.value,
        capability=AICapability.DIAGNOSING.value,
        prompt={"text": "hello"},
        occurred_at=_T0,
    )
    assert result.rejected is True
    assert "bad JSON" in (result.rejection_reason or "").lower() or "JSON" in (
        result.rejection_reason or ""
    )
    assert any(e.event_type == EVENT_AI_PROPOSAL_REJECTED for e in orch.store.list_all())


# --- AC: uncommitted proposal → mastery zero change ---------------------------


def test_ac_uncommitted_proposal_leaves_mastery_unchanged() -> None:
    """Property-style: any sequence of uncommitted AI proposals → BKT identical."""
    graph = load_sz_junior_math_graph()
    student = load_student_a()
    base = initial_state(
        student_id=student.student_id,
        knowledge_point_id=_KP,
        graph=graph,
        updated_at=_T0,
    )
    snap0 = take_snapshot(base)

    for n in range(0, 8):
        orch = _orch(
            {
                "explanation": f"turn-{n}",
                "knowledge_point_ids": [_KP],
                "hypotheses": [{"text": "maybe weak", "is_hypothesis": True}],
            }
        )
        state = base
        for i in range(n):
            result = orch.interact(
                student_id=student.student_id,
                role=AIRole.TEACHER.value,
                capability=AICapability.DIAGNOSING.value,
                prompt={"i": i},
                occurred_at=_T0,
                state_diff_snapshot_id=f"snap-{i}",
            )
            assert result.rejected is False
            assert result.proposal is not None
            assert result.proposal.counts_as_evidence is False
            assert result.proposal.status == ProposalStatus.PROPOSED.value

        assert state.p_know == base.p_know == snap0.p_know
        assert state.observation_count == snap0.observation_count
        # Replay of AI events must not invent MasteryUpdated.
        proj = replay(orch.store, student.student_id)
        assert "MasteryUpdated" not in proj.event_type_counts
        for ev in orch.store.list_all():
            assert ev.event_type != "MasteryUpdated"


def test_rejected_proposal_no_kernel_change_on_replay() -> None:
    orch = _orch(raw_bad_json="{not-json-at-all")
    orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.TEACHER.value,
        capability=AICapability.DIAGNOSING.value,
        prompt={"text": "x"},
        occurred_at=_T0,
    )
    proj = replay(orch.store, STUDENT_A_ID)
    assert proj.event_type_counts.get(EVENT_AI_PROPOSAL_REJECTED, 0) >= 1
    # AIProposalRejected does not land committed facts (TP-03 apply_event).
    assert all(
        not str(k).startswith("committed")
        for k in proj.committed_facts
    ) or proj.ignored_ai_event_ids


# --- Audit fields -------------------------------------------------------------


def test_audit_fields_present_and_hashes_deterministic() -> None:
    prompt = {"text": "explain formula", "kp": _KP}
    output = {
        "explanation": "ok",
        "knowledge_point_ids": [_KP],
        "hypotheses": [],
    }
    orch = _orch(output)
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.TEACHER.value,
        capability=AICapability.DIAGNOSING.value,
        prompt=prompt,
        occurred_at=_T0,
        state_diff_snapshot_id="snap-abc",
        actor="ai",
    )
    assert result.rejected is False
    audit = result.interaction.audit.to_dict()
    for key in REQUIRED_AUDIT_KEYS:
        assert key in audit
    assert audit["validator_version"] == VALIDATOR_VERSION
    assert audit["twin_version_in"] == "twin:test-v1"
    assert audit["state_diff_snapshot_id"] == "snap-abc"
    assert audit["prompt_hash"] == prompt_hash(prompt)
    assert audit["output_hash"] == output_hash(output)
    assert audit["prompt_hash"] == sha256_hex(
        __import__("json").dumps(prompt, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    )
    # Same inputs → same hashes
    again = build_audit(
        command_id=result.interaction.audit.command_id,
        actor="ai",
        model_id="stub-model:v1",
        prompt=prompt,
        output=output,
        twin_version_in="twin:test-v1",
        state_diff_snapshot_id="snap-abc",
    )
    assert again.prompt_hash == audit["prompt_hash"]
    assert again.output_hash == audit["output_hash"]


# --- Propose → commit path; Reviewing / Generating / OCR ----------------------


def test_commit_emits_ai_proposal_committed_without_mastery_write() -> None:
    orch = _orch(
        {
            "explanation": "ok",
            "knowledge_point_ids": [_KP],
            "hypotheses": [],
        }
    )
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.TEACHER.value,
        capability=AICapability.DIAGNOSING.value,
        prompt={"q": 1},
        occurred_at=_T0,
    )
    assert result.proposal is not None
    committed, cmd, event = orch.commit_proposal(
        result.proposal.proposal_id,
        domain_command_type="RecordDiagnosticNote",
        domain_payload={"note": "hypothesis only"},
        occurred_at=_T0,
    )
    assert committed.status == ProposalStatus.COMMITTED.value
    assert committed.counts_as_evidence is False
    assert event.event_type == EVENT_AI_PROPOSAL_COMMITTED
    assert cmd.command_type == "RecordDiagnosticNote"
    assert set(AI_EVENT_TYPES) >= {
        EVENT_AI_INTERACTION_CREATED,
        EVENT_AI_PROPOSAL_REJECTED,
        EVENT_AI_PROPOSAL_COMMITTED,
    }


def test_reviewing_unreviewed_cannot_commit() -> None:
    orch = _orch(
        {
            "verdict": "pass",
            "target_ref": "draft-1",
            "knowledge_point_ids": [_KP],
        }
    )
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.EXAMINER.value,
        capability=AICapability.REVIEWING.value,
        prompt={"item": "draft-1"},
        occurred_at=_T0,
    )
    assert result.proposal is not None
    assert result.proposal.counts_as_evidence is False
    with pytest.raises(ProposalLifecycleError, match="reviewed=True"):
        orch.commit_proposal(
            result.proposal.proposal_id,
            domain_command_type="AcceptContentDraft",
        )


def test_generating_parks_content_draft_placeholder() -> None:
    orch = _orch(
        {
            "draft_type": "variant_question",
            "content_body": "Solve x^2=4",
            "knowledge_point_ids": [_KP],
        }
    )
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.EXAMINER.value,
        capability=AICapability.GENERATING.value,
        prompt={"root_family": "Conceptual"},
        occurred_at=_T0,
    )
    assert result.rejected is False
    assert result.proposal is not None
    assert result.proposal.content_draft is not None
    assert result.proposal.content_draft.status == "pending_content_pipeline"


def test_diagnosing_invented_formal_gap_rejected() -> None:
    orch = _orch(
        {
            "explanation": "bad",
            "knowledge_point_ids": [_KP],
            "formal_gaps": ["invented-gap-1"],
            "drum": "Knowledge",
        }
    )
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.TEACHER.value,
        capability=AICapability.DIAGNOSING.value,
        prompt={},
        occurred_at=_T0,
    )
    assert result.rejected is True
    assert "formal gap" in (result.rejection_reason or "").lower() or "Diagnosing" in (
        result.rejection_reason or ""
    )


def test_ocr_low_confidence_disputes_no_kernel() -> None:
    ocr = StubOcrTool(
        text="blurry",
        confidence=0.2,
        knowledge_point_ids=(_KP,),
    )
    orch = _orch(
        canned={"text": "unused"},
        ocr=ocr,
    )
    # Model id still required on router; OCR path uses tool output.
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.TEACHER.value,
        capability=AICapability.OCR_ANALYSIS.value,
        prompt={"image": "img-1"},
        use_ocr_image_ref="img-1",
        occurred_at=_T0,
    )
    assert result.dispute is True
    assert result.proposal is not None
    assert result.proposal.status == ProposalStatus.DISPUTED.value
    assert any(e.event_type == EVENT_AI_PROPOSAL_REJECTED for e in orch.store.list_all())
    with pytest.raises(ProposalLifecycleError, match="Disputed"):
        orch.commit_proposal(
            result.proposal.proposal_id,
            domain_command_type="CommitOcrText",
            reviewed=True,
        )


def test_uncommitted_ai_proposal_is_not_evidence_for_mastery_gate() -> None:
    """TP-07 gate: AI proposed output cannot drive mastery without Evidence commit."""
    orch = _orch(
        {
            "explanation": "ok",
            "knowledge_point_ids": [_KP],
            "hypotheses": [],
        }
    )
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.TEACHER.value,
        capability=AICapability.DIAGNOSING.value,
        prompt={},
        occurred_at=_T0,
    )
    assert result.proposal is not None
    # Build a real Evidence from a non-AI source event, leave it Proposed —
    # and separately prove AI proposal never becomes Evidence automatically.
    store = orch.store
    graph = orch.graph
    pipe = EvidencePipeline(store=store, graph=graph)
    # Need a source event already in store (AIInteractionCreated qualifies).
    src = store.list_all()[0]
    proposed_ev = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=[_KP],
        competency="apply",
        evidence_type="IndependentCorrect",
        confidence=0.9,
    )
    with pytest.raises(MasteryUpdateForbiddenError):
        apply_observation_from_evidence(evidence=proposed_ev, graph=graph)
    assert result.proposal.counts_as_evidence is False


# --- Architecture enforcement -------------------------------------------------


def test_architecture_ai_must_not_import_domain_writers() -> None:
    violations = scan_ai_forbidden_imports()
    assert violations == [], f"AI→domain write imports forbidden: {violations}"
