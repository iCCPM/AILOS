"""TP-04: knowledge graph L1/L2 + 7 edges; enablement filter (T-G1 / T-SCP1)."""

from __future__ import annotations

import pytest

from ailos_domain.fixtures import load_student_a, load_student_b
from ailos_domain.knowledge import (
    CANONICAL_EDGE_TYPES,
    EdgeType,
    KnowledgeEdge,
    KnowledgeGraph,
    KnowledgeGraphError,
    KnowledgePoint,
    SubjectNotEnabledForDispatchError,
    assert_dispatchable,
    dispatchable_edges,
    dispatchable_nodes,
    is_dispatchable_to,
    load_multi_subject_catalog,
    load_sz_junior_math_graph,
    mastery_attachment_grain,
)
from ailos_domain.knowledge.fixtures import (
    ALG_QUAD_L3_IDS,
    ALG_QUAD_L4_IDS,
    AUTHORITATIVE_L1_IDS,
    AUTHORITATIVE_L2_IDS,
    EXPANSION_L3_IDS,
    EXPANSION_L4_IDS,
)
from ailos_domain.knowledge.l34_catalog import ZKS_UNEXPANDED_L2_IDS
from ailos_domain.knowledge.models import KnowledgePointStatus
from ailos_domain.subjects import CONTENT_PACK_SZ_JUNIOR_MATH, Subject


def _sample_node(**overrides: object) -> KnowledgePoint:
    base: dict[str, object] = {
        "id": "X",
        "subject": Subject.MATHEMATICS.value,
        "stage": "junior_7_9",
        "level": 2,
        "parent_id": "ALG",
        "name": "样例",
        "description": "d",
        "grade": "7",
        "difficulty": 0.5,
        "importance": 0.5,
        "estimated_learning_time_min": 60,
        "exam_weight": None,
        "content_pack": CONTENT_PACK_SZ_JUNIOR_MATH,
        "status": KnowledgePointStatus.PUBLISHED.value,
        "bnup_ref": None,
        "curriculum_ref": None,
    }
    base.update(overrides)
    return KnowledgePoint(**base)  # type: ignore[arg-type]


def test_canonical_edge_types_are_seven() -> None:
    assert CANONICAL_EDGE_TYPES == frozenset(
        {
            "Prerequisite",
            "Successor",
            "Related",
            "Contains",
            "Transfer",
            "Equivalent",
            "Derived",
        }
    )
    assert len(EdgeType) == 7


def test_graph_is_not_tree_only_api() -> None:
    graph = load_sz_junior_math_graph()
    stored = graph.stored_edge_types()
    # Must not collapse to Contains-only tree.
    assert EdgeType.PREREQUISITE.value in stored
    assert EdgeType.CONTAINS.value in stored
    assert EdgeType.TRANSFER.value in stored
    assert EdgeType.EQUIVALENT.value in stored
    assert EdgeType.RELATED.value in stored
    assert EdgeType.DERIVED.value in stored
    assert EdgeType.SUCCESSOR.value in stored
    assert stored == CANONICAL_EDGE_TYPES


def test_sz_junior_math_publishes_authoritative_l1_l2() -> None:
    graph = load_sz_junior_math_graph()
    l1 = {n.id for n in graph.nodes(level=1)}
    l2 = {n.id for n in graph.nodes(level=2)}
    assert list(AUTHORITATIVE_L1_IDS) == ["ALG", "FUN", "GEO", "STP", "MOD", "ZKS"]
    assert l1 == set(AUTHORITATIVE_L1_IDS)
    assert len(l2) == 53
    assert l2 == set(AUTHORITATIVE_L2_IDS)


def test_alg_quad_l3_l4_example_data() -> None:
    graph = load_sz_junior_math_graph()
    # ALG-QUAD 范例保持原样（§4），并包含在全量展开（§4b）之中。
    l3_ids = {n.id for n in graph.nodes(level=3)}
    l4_ids = {n.id for n in graph.nodes(level=4)}
    assert set(ALG_QUAD_L3_IDS) <= l3_ids
    assert set(ALG_QUAD_L4_IDS) <= l4_ids
    assert mastery_attachment_grain(graph, "ALG-QUAD") == "l4"
    assert mastery_attachment_grain(graph, "ALG-QUAD-L4-disc") == "l4"


def test_full_l3_l4_expansion_published() -> None:
    """§4b（owner 2026-08-17 裁决）：非 ZKS L2 全部展开；ZKS 引用型不展开。"""
    graph = load_sz_junior_math_graph()
    l3_ids = {n.id for n in graph.nodes(level=3)}
    l4_ids = {n.id for n in graph.nodes(level=4)}
    assert set(EXPANSION_L3_IDS) == l3_ids - set(ALG_QUAD_L3_IDS)
    assert set(EXPANSION_L4_IDS) == l4_ids - set(ALG_QUAD_L4_IDS)
    # 展开后的 L2 mastery 粒度升级为 l4（不再 l2_fallback）。
    assert mastery_attachment_grain(graph, "ALG-RAT") == "l4"
    # ZKS 专题引用其他节点、不发明新数学对象：维持显式 l2_fallback。
    for zks_id in ZKS_UNEXPANDED_L2_IDS:
        assert mastery_attachment_grain(graph, zks_id) == "l2_fallback"
    # 每个非 ZKS L2 都有 L4 叶子。
    for l2_id in AUTHORITATIVE_L2_IDS:
        if l2_id in ZKS_UNEXPANDED_L2_IDS:
            continue
        assert mastery_attachment_grain(graph, l2_id) == "l4"


def test_prerequisite_closure_fixture() -> None:
    """DEPENDENCY_GRAPH §7.1: ancestors(FUN-QUAD) includes critical chain."""
    graph = load_sz_junior_math_graph()
    assert graph.is_dag()
    ancestors = graph.ancestors("FUN-QUAD")
    required = {"ALG-EXP", "ALG-FAC", "ALG-QUAD", "GEO-COORD", "FUN-LIN"}
    assert required <= ancestors
    closure = graph.prerequisite_closure("FUN-QUAD")
    assert closure == ancestors | {"FUN-QUAD"}
    # Critical path skeleton present
    assert "ALG-MUL" in ancestors
    assert "ALG-EXP" in graph.ancestors("ALG-FAC")


def test_successor_derived_from_prerequisite() -> None:
    graph = load_sz_junior_math_graph()
    # Stored Successor ALG-FAC → ALG-QUAD
    assert "ALG-QUAD" in graph.successors("ALG-FAC")
    # Derived when no stored Successor: ALG-EXP → ALG-MUL as Prerequisite
    assert "ALG-MUL" in graph.successors("ALG-EXP")
    projected = { (e.from_id, e.to_id) for e in graph.derived_successor_edges() }
    assert ("ALG-MUL", "ALG-EXP") in projected


def test_node_edge_dict_matches_contract_fields() -> None:
    graph = load_sz_junior_math_graph()
    node = graph.require_node("ALG-QUAD").to_dict()
    edge = graph.edges(edge_type=EdgeType.PREREQUISITE)[0].to_dict()
    assert set(node) == {
        "id",
        "subject",
        "stage",
        "level",
        "parent_id",
        "name",
        "description",
        "grade",
        "difficulty",
        "importance",
        "estimated_learning_time_min",
        "exam_weight",
        "content_pack",
        "status",
        "bnup_ref",
        "curriculum_ref",
    }
    assert set(edge) == {"from_id", "to_id", "type"}


def test_multi_subject_nodes_storable_but_not_dispatched_to_student_a() -> None:
    graph = load_multi_subject_catalog()
    student_a = load_student_a()
    physics = graph.require_node("PHY-CIRCUIT")
    math = graph.require_node("ALG-QUAD")

    assert physics.subject == Subject.PHYSICS.value
    assert graph.get_node("PHY") is not None

    assert is_dispatchable_to(student_a, math)
    assert not is_dispatchable_to(student_a, physics)
    with pytest.raises(SubjectNotEnabledForDispatchError):
        assert_dispatchable(student_a, physics)

    dispatched_ids = {n.id for n in dispatchable_nodes(student_a, graph)}
    assert "ALG-QUAD" in dispatched_ids
    assert "PHY" not in dispatched_ids
    assert "PHY-CIRCUIT" not in dispatched_ids

    for edge in dispatchable_edges(student_a, graph):
        assert edge.from_id in dispatched_ids
        assert edge.to_id in dispatched_ids


def test_student_b_receives_no_dispatch() -> None:
    graph = load_multi_subject_catalog()
    student_b = load_student_b()
    assert dispatchable_nodes(student_b, graph) == ()
    assert dispatchable_edges(student_b, graph) == ()
    with pytest.raises(SubjectNotEnabledForDispatchError):
        assert_dispatchable(student_b, graph.require_node("ALG-QUAD"))


def test_enablement_is_config_not_hardcoded_subject_ban() -> None:
    """Domain models Physics; only student config blocks dispatch (A1)."""
    graph = KnowledgeGraph()
    graph.add_node(
        _sample_node(
            id="PHY",
            subject=Subject.PHYSICS.value,
            level=1,
            parent_id=None,
            content_pack=None,
        )
    )
    # Student with Physics enabled would accept it — prove filter is config-driven.
    from ailos_domain.identity import Account
    from ailos_domain.student import StudentProfile, register_student
    from ailos_domain.subjects import Stage, TargetExam

    profile = StudentProfile(
        enabled_subjects=frozenset({Subject.PHYSICS.value}),
        target_exam=TargetExam.SHENZHEN_ZHONGKAO.value,
        stage=Stage.JUNIOR_7_9.value,
        content_packs_enabled=frozenset(),
    )
    student = register_student(Account.create(), profile).student
    assert is_dispatchable_to(student, graph.require_node("PHY"))
    # Same node blocked for student A fixture (Mathematics only).
    assert not is_dispatchable_to(load_student_a(), graph.require_node("PHY"))


def test_reject_unknown_edge_type_and_duplicate() -> None:
    graph = KnowledgeGraph()
    graph.add_node(_sample_node(id="A", parent_id=None, level=1))
    graph.add_node(_sample_node(id="B", parent_id="A"))
    with pytest.raises(ValueError, match="unknown edge type"):
        KnowledgeEdge(from_id="A", to_id="B", type="ParentOf")
    edge = KnowledgeEdge(from_id="A", to_id="B", type=EdgeType.RELATED.value)
    graph.add_edge(edge)
    with pytest.raises(KnowledgeGraphError, match="duplicate edge"):
        graph.add_edge(edge)
