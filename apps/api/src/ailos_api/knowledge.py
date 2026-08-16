"""Knowledge map query adapter — field names from packages/contracts KnowledgeMapQuery.

HTTP transport remains skeleton; this module is the real Query shape for TP-04.
"""

from __future__ import annotations

from typing import Any

from ailos_domain.fixtures import load_student_a
from ailos_domain.knowledge import (
    dispatchable_edges,
    dispatchable_nodes,
    load_multi_subject_catalog,
)
from ailos_domain.student import Student


def knowledge_points_query(
    student: Student | None = None,
    *,
    include_non_dispatchable: bool = False,
) -> list[dict[str, Any]]:
    """Return KnowledgePoint dicts (DATABASE_SCHEMA §2 / contracts).

    Default: filter by student enablement (T-SCP1). Full catalog still modelable.
    """
    graph = load_multi_subject_catalog()
    if include_non_dispatchable:
        return graph.nodes_as_dicts()
    target = student if student is not None else load_student_a()
    return [n.to_dict() for n in dispatchable_nodes(target, graph)]


def knowledge_edges_query(
    student: Student | None = None,
    *,
    include_non_dispatchable: bool = False,
) -> list[dict[str, Any]]:
    """Return KnowledgeEdge dicts (from_id / to_id / type)."""
    graph = load_multi_subject_catalog()
    if include_non_dispatchable:
        return graph.edges_as_dicts()
    target = student if student is not None else load_student_a()
    return [e.to_dict() for e in dispatchable_edges(target, graph)]


def knowledge_map_partial_query(student: Student | None = None) -> dict[str, Any]:
    """Student-scoped map payload aligned with KnowledgeMapQuery node/edge fields.

    mastery_states / goal_portrait remain other TPs — not filled here.
    """
    target = student if student is not None else load_student_a()
    return {
        "student_profile": target.to_profile_dict(),
        "knowledge_points": knowledge_points_query(target),
        "knowledge_edges": knowledge_edges_query(target),
    }
