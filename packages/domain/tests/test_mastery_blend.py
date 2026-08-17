"""TP-10: versioned mastery blend read model + L2 rollup (T-M1)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from ailos_domain.evidence import EvidencePipeline
from ailos_domain.events import EventEnvelope, InMemoryEventStore
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.mastery import (
    BLEND_FORMULA_VERSION,
    apply_observation_from_evidence,
    blend_params_snapshot,
    display_mastery,
    evidence_insufficient,
    initial_state,
    leaf_ids_for_l2,
    read_view_from_snapshot,
    rollup_l2,
    take_snapshot,
)


def test_blend_params_are_pinned() -> None:
    snap = blend_params_snapshot()
    assert snap["blend_formula_version"] == "mastery-blend:v1"
    assert snap["w_p_know"] == 0.45
    assert snap["w_retrievability"] == 0.35
    assert snap["w_transfer_readiness"] == 0.20
    assert snap["confidence_pseudocount"] == 5
    assert snap["transfer_readiness_base"] == 0.5
    assert snap["transfer_readiness_per_obs"] == 0.1
    assert snap["min_observations_for_sufficient_evidence"] == 3
    assert snap["l2_rollup_method"] == "mean_of_leaf_display_mastery"


def test_display_mastery_od_mastery_blend_formula() -> None:
    """Fixed I/O for OD-MASTERY-BLEND weights."""
    got = display_mastery(p_know=0.48, retrievability=0.41, transfer_readiness=0.2)
    assert got == pytest.approx(0.3995, abs=1e-12)
    got2 = display_mastery(p_know=0.66, retrievability=0.72, transfer_readiness=0.35)
    assert got2 == pytest.approx(0.619, abs=1e-12)


def test_snapshot_records_blend_formula_version() -> None:
    """AC: 公式版本入快照."""
    graph = load_sz_junior_math_graph()
    state = initial_state(
        student_id=STUDENT_A_ID,
        knowledge_point_id="ALG-QUAD-L4-formula",
        graph=graph,
        updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    snap = take_snapshot(
        state,
        retrievability=0.5,
        stability_days=2.0,
        difficulty=5.0,
    )
    assert snap.blend_formula_version == BLEND_FORMULA_VERSION == "mastery-blend:v1"
    assert snap.to_dict()["blend_formula_version"] == "mastery-blend:v1"

    store = InMemoryEventStore()
    src = EventEnvelope.create(
        event_type="QuestionAttempted",
        student_id=STUDENT_A_ID,
        producer_context="test",
        payload={},
        event_id=uuid4(),
        occurred_at=datetime(2026, 8, 16, 12, 1, tzinfo=UTC),
    )
    store.append(src)
    pipe = EvidencePipeline(store=store, graph=graph)
    proposed = pipe.propose(
        student_id=STUDENT_A_ID,
        source_event_ids=[src.event_id],
        knowledge_point_ids=["ALG-QUAD-L4-formula"],
        competency="apply",
        evidence_type="IndependentCorrect",
        confidence=0.9,
    )
    committed = pipe.commit(proposed.evidence_id)
    _, snap2 = apply_observation_from_evidence(
        evidence=committed, graph=graph, state=state
    )
    assert snap2 is not None
    assert snap2.blend_formula_version == "mastery-blend:v1"


def test_read_view_exposes_continuous_value_and_evidence_count() -> None:
    graph = load_sz_junior_math_graph()
    state = initial_state(
        student_id=STUDENT_A_ID,
        knowledge_point_id="ALG-QUAD-L4-disc",
        graph=graph,
        updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    from ailos_domain.mastery.models import BktSkillState

    rich = BktSkillState(
        key=state.key,
        p_know=0.48,
        params=state.params,
        algorithm_bkt=state.algorithm_bkt,
        observation_count=6,
        confidence_of_estimate=6 / 11,
        transfer_readiness=0.2,
        updated_at=state.updated_at,
        last_event_id=uuid4(),
    )
    snap = take_snapshot(rich, retrievability=0.41)
    view = read_view_from_snapshot(snap)
    assert view.display_mastery == pytest.approx(0.3995, abs=1e-12)
    assert view.observation_count == 6
    assert view.evidence_insufficient is False
    assert view.blend_formula_version == "mastery-blend:v1"
    payload = view.to_contract_dict()
    assert "mastery_percent" not in payload
    assert payload["display_mastery"] == pytest.approx(0.3995)
    assert payload["observation_count"] == 6


def test_evidence_insufficient_below_floor() -> None:
    assert evidence_insufficient(0) is True
    assert evidence_insufficient(2) is True
    assert evidence_insufficient(3) is False


def test_l2_rollup_mean_of_leaves_is_read_only() -> None:
    graph = load_sz_junior_math_graph()
    leaves = leaf_ids_for_l2(graph, "ALG-QUAD")
    assert "ALG-QUAD-L4-formula" in leaves
    assert "ALG-QUAD-L4-disc" in leaves

    views = {}
    for lid in leaves:
        st = initial_state(
            student_id=STUDENT_A_ID,
            knowledge_point_id=lid,
            graph=graph,
            updated_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
        )
        from ailos_domain.mastery.models import BktSkillState

        rich = BktSkillState(
            key=st.key,
            p_know=0.5,
            params=st.params,
            algorithm_bkt=st.algorithm_bkt,
            observation_count=4,
            confidence_of_estimate=4 / 9,
            transfer_readiness=0.0,
            updated_at=st.updated_at,
            last_event_id=None,
        )
        views[lid] = read_view_from_snapshot(
            take_snapshot(rich, retrievability=0.5)
        )

    rollup = rollup_l2(
        graph=graph,
        l2_id="ALG-QUAD",
        student_id=STUDENT_A_ID,
        leaf_views=views,
    )
    expected = display_mastery(p_know=0.5, retrievability=0.5, transfer_readiness=0.0)
    assert rollup.display_mastery == pytest.approx(expected)
    assert rollup.observation_count == 4 * len(leaves)
    assert rollup.rollup_method == "mean_of_leaf_display_mastery"
    assert rollup.blend_formula_version == "mastery-blend:v1"
    # Rollup is not a steppable mastery_state — no p_know / algorithm_bkt on payload.
    payload = rollup.to_contract_dict()
    assert "p_know" not in payload
    assert "mastery_percent" not in payload


def test_l2_fallback_leaf_is_self() -> None:
    graph = load_sz_junior_math_graph()
    # ZKS 引用型专题不展开 L4：l2_fallback 时叶子即自身。
    assert leaf_ids_for_l2(graph, "ZKS-CAP") == ("ZKS-CAP",)
