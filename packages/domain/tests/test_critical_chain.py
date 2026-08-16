"""TP-13: Critical learning chain — CCPM §3 + 整式→二次函数 min-path proof (T-CCPM1)."""

from __future__ import annotations

import pytest

from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning import (
    QUAD_CHAIN_MIN_PATH,
    EmptyCriticalChainError,
    PlanValidationError,
    assert_chain_covers_min_path,
    build_critical_chain,
    unmastered_display_mastery_for_quad_path,
    validate_plan_structure,
)
from ailos_domain.planning.models import CriticalLearningChain


def test_quad_fixture_min_path_on_weighted_longest_chain() -> None:
    """整式…二次函数：链必须覆盖 DEPENDENCY 最小路径子序列（非教材章序）。"""
    graph = load_sz_junior_math_graph()
    mastery = unmastered_display_mastery_for_quad_path()
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=mastery,
    )
    assert chain.node_ids[-1] == "FUN-QUAD"
    assert_chain_covers_min_path(chain, QUAD_CHAIN_MIN_PATH)
    # Not a textbook dump of every L2 — only unresolved longest path.
    assert set(chain.node_ids) <= set(chain.unresolved_ids)
    # Ordered nodes, not a date table.
    assert isinstance(chain.node_ids, tuple)


def test_empty_u_yields_illegal_empty_chain() -> None:
    graph = load_sz_junior_math_graph()
    mastery = unmastered_display_mastery_for_quad_path(
        mastered_extra={nid: 1.0 for nid in graph.prerequisite_closure("FUN-QUAD")}
    )
    with pytest.raises(EmptyCriticalChainError):
        build_critical_chain(graph, ("FUN-QUAD",), display_mastery=mastery)


def test_plan_without_chain_illegal() -> None:
    empty = CriticalLearningChain(
        node_ids=(),
        weights=(),
        target_ids=frozenset({"FUN-QUAD"}),
        unresolved_ids=frozenset(),
    )
    with pytest.raises(PlanValidationError, match="critical chain"):
        validate_plan_structure(chain=empty, items=())


def test_drum_merge_recomputes_when_missing() -> None:
    graph = load_sz_junior_math_graph()
    # Partially mastered so default chain is short; drum on ALG-FAC forces merge.
    mastery = unmastered_display_mastery_for_quad_path(
        mastered_extra={
            "ALG-EXP": 0.95,
            "ALG-MUL": 0.95,
            "ALG-FAC": 0.1,
            "ALG-QUAD": 0.1,
            "GEO-COORD": 0.95,
            "FUN-LIN": 0.95,
            "FUN-QUAD": 0.1,
        }
    )
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=mastery,
        drum_target_id="ALG-FAC",
    )
    assert "ALG-FAC" in chain.node_ids
    assert chain.drum_merged is True


def test_forgetting_red_keeps_mastered_node_in_u() -> None:
    graph = load_sz_junior_math_graph()
    mastery = unmastered_display_mastery_for_quad_path(
        mastered_extra={nid: 0.95 for nid in graph.prerequisite_closure("FUN-QUAD")}
    )
    # Only ALG-FAC is forgetting-red → U non-empty.
    chain = build_critical_chain(
        graph,
        ("FUN-QUAD",),
        display_mastery=mastery,
        forgetting_red_ids=frozenset({"ALG-FAC"}),
    )
    assert "ALG-FAC" in chain.node_ids
