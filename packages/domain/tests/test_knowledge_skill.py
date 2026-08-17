"""TP-05: Skill × KnowledgePoint matrix + Bloom competency vector (T-C1)."""

from __future__ import annotations

import pytest

from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge import (
    CANONICAL_BLOOM_LEVELS,
    BloomLevel,
    CompetencyStore,
    KnowledgePointSkill,
    MasteryCompetency,
    Skill,
    SkillMatrix,
    SkillMatrixError,
    competency_attachment_grain,
    load_bloom_skill_matrix,
    load_student_a_competency_store,
    load_sz_junior_math_graph,
    mastery_attachment_grain,
    verified_highest_bloom,
)
from ailos_domain.knowledge.fixtures import ALG_QUAD_L4_IDS, EXPANSION_L4_IDS
from ailos_domain.knowledge.skill_fixtures import (
    BLOOM_SKILL_IDS,
    EXPECTED_VERIFIED_HIGHEST,
)


def test_canonical_bloom_levels_are_six() -> None:
    assert CANONICAL_BLOOM_LEVELS == frozenset(
        {"recall", "understand", "apply", "analyze", "evaluate", "create"}
    )
    assert len(BloomLevel) == 6


def test_skill_matrix_is_not_a_bloom_tree() -> None:
    matrix = load_bloom_skill_matrix()
    assert matrix.is_matrix_not_tree()
    # Same reusable Bloom skill hangs on every L4 — ALG-QUAD 范例 + §4b 全量展开。
    recall_kps = matrix.kps_for_skill(BLOOM_SKILL_IDS["recall"])
    assert set(recall_kps) == set(ALG_QUAD_L4_IDS) | set(EXPANSION_L4_IDS)
    # Same L4 links multiple skills / bloom axes.
    formula_blooms = matrix.bloom_levels_for_kp("ALG-QUAD-L4-formula")
    assert {"recall", "understand", "apply", "analyze"} <= formula_blooms


def test_expansion_l4s_link_four_core_blooms() -> None:
    """§4b 展开的每个 L4 都挂齐 recall/understand/apply/analyze 四层（evaluate/create P1 不挂）。"""
    matrix = load_bloom_skill_matrix()
    core = {"recall", "understand", "apply", "analyze"}
    for kp_id in EXPANSION_L4_IDS:
        assert matrix.bloom_levels_for_kp(kp_id) == core


def test_duplicate_matrix_link_rejected() -> None:
    matrix = SkillMatrix()
    matrix.add_skill(
        Skill(
            skill_id="bloom-recall",
            bloom_level="recall",
            description="d",
        )
    )
    matrix.link(
        KnowledgePointSkill(
            knowledge_point_id="ALG-QUAD-L4-disc",
            skill_id="bloom-recall",
        )
    )
    with pytest.raises(SkillMatrixError, match="duplicate"):
        matrix.link(
            KnowledgePointSkill(
                knowledge_point_id="ALG-QUAD-L4-disc",
                skill_id="bloom-recall",
            )
        )


def test_recall_and_apply_independent_on_same_l4() -> None:
    """AC / DATA_EVIDENCE §103: Recall 高 Apply 低 is a legal state."""
    store = load_student_a_competency_store()
    kp = "ALG-QUAD-L4-complete-square"
    recall = store.require(STUDENT_A_ID, kp, "recall")
    apply = store.require(STUDENT_A_ID, kp, "apply")
    assert recall.value >= 0.8
    assert apply.value <= 0.3
    assert recall.value != apply.value
    vector = store.vector_dict(STUDENT_A_ID, kp)
    assert set(vector) == {"recall", "apply"}
    assert "mastery" not in vector
    assert vector["recall"] > vector["apply"]


def test_mastery_competency_forbids_collapsed_mastery_column() -> None:
    row = MasteryCompetency(
        student_id=str(STUDENT_A_ID),
        knowledge_point_id="ALG-QUAD-L4-formula",
        bloom_level="apply",
        value=0.8,
    )
    payload = row.to_dict()
    assert set(payload) == {
        "student_id",
        "knowledge_point_id",
        "bloom_level",
        "value",
    }
    assert "mastery" not in payload
    assert "mastery_percent" not in payload


def test_verified_highest_bloom_matches_portrait_sync_table() -> None:
    store = load_student_a_competency_store()
    for kp_id, expected in EXPECTED_VERIFIED_HIGHEST.items():
        assert verified_highest_bloom(store, STUDENT_A_ID, kp_id) == expected


def test_bloom_cross_does_not_silently_change_grain() -> None:
    graph = load_sz_junior_math_graph()
    for kp_id in ALG_QUAD_L4_IDS:
        grain = mastery_attachment_grain(graph, kp_id)
        assert grain == "l4"
        assert competency_attachment_grain(graph, kp_id) == grain
    # ZKS 引用型专题无 L4 descendants：显式 l2_fallback；Bloom 不得提升粒度。
    assert mastery_attachment_grain(graph, "ZKS-CAP") == "l2_fallback"
    assert competency_attachment_grain(graph, "ZKS-CAP") == "l2_fallback"
    # 已展开 L2（§4b 全量展开）粒度为 l4。
    assert mastery_attachment_grain(graph, "GEO-BASIC") == "l4"
    assert competency_attachment_grain(graph, "GEO-BASIC") == "l4"


def test_competency_store_keeps_axes_separate_after_upsert() -> None:
    store = CompetencyStore()
    sid = str(STUDENT_A_ID)
    kp = "ALG-QUAD-L4-disc"
    store.upsert(
        MasteryCompetency(
            student_id=sid, knowledge_point_id=kp, bloom_level="recall", value=0.9
        )
    )
    store.upsert(
        MasteryCompetency(
            student_id=sid, knowledge_point_id=kp, bloom_level="apply", value=0.1
        )
    )
    # Updating apply must not clobber recall.
    store.upsert(
        MasteryCompetency(
            student_id=sid, knowledge_point_id=kp, bloom_level="apply", value=0.2
        )
    )
    assert store.require(sid, kp, "recall").value == 0.9
    assert store.require(sid, kp, "apply").value == 0.2
