"""Mastery attachment grain — default L4; explicit l2_fallback when no L4 (R-L4-01)."""

from __future__ import annotations

from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import EdgeType


def mastery_attachment_grain(graph: KnowledgeGraph, node_id: str) -> str:
    """Return ``l4`` when the node is L4 or an L2 with L4 descendants; else ``l2_fallback``.

    Never silently change grain: callers must persist this explicit label.
    """
    node = graph.require_node(node_id)
    if node.level == 4:
        return "l4"
    if node.level != 2:
        raise ValueError(
            f"mastery attachment only defined for L2/L4; got level={node.level} id={node_id}"
        )
    if _has_l4_under(graph, node_id):
        return "l4"
    return "l2_fallback"


def _has_l4_under(graph: KnowledgeGraph, l2_id: str) -> bool:
    """Walk Contains/Derived outward from L2 looking for level-4 nodes."""
    seen: set[str] = set()
    stack = [l2_id]
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        for edge in graph.edges():
            if edge.from_id != current:
                continue
            if edge.type not in (
                EdgeType.CONTAINS.value,
                EdgeType.DERIVED.value,
            ):
                continue
            child = graph.require_node(edge.to_id)
            if child.level == 4:
                return True
            if child.level in (2, 3):
                stack.append(child.id)
    return False
