"""Mastery attachment grain — default L4; explicit l2_fallback when no L4 (R-L4-01).

``resolve_attachment_grain`` is the shared FSRS/BKT attachment rule (TP-08/TP-09).
Never silently change grain; callers must persist the explicit label.
"""

from __future__ import annotations

from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import EdgeType


class GrainResolutionError(ValueError):
    """Attachment grain cannot be resolved without a silent upgrade/downgrade."""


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


def resolve_attachment_grain(graph: KnowledgeGraph, knowledge_point_id: str) -> str:
    """Explicit grain for Mastery (BKT/FSRS) cards. Shared by TP-08 and TP-09.

    - L4 node → ``l4``
    - L2 without L4 descendants → ``l2_fallback``
    - L2 that already has L4 children → refuse (must attach to an L4 id)
    """
    node = graph.require_node(knowledge_point_id)
    if node.level == 4:
        return "l4"
    if node.level == 2:
        grain = mastery_attachment_grain(graph, knowledge_point_id)
        if grain == "l4":
            raise GrainResolutionError(
                f"mastery must attach to an L4 under {knowledge_point_id!r}; "
                "silent L2 attach forbidden when L4 exists"
            )
        return "l2_fallback"
    raise GrainResolutionError(
        f"mastery attachment only for L2/L4; got level={node.level} id={knowledge_point_id}"
    )


def has_l4_descendant(graph: KnowledgeGraph, l2_id: str) -> bool:
    """Public check: does this L2 have published L4 descendants (Contains/Derived)?

    Shared by mastery grain (R-L4-01) and the Content QA gate (CONTENT_ENGINE §6
    收紧 2026-08-17：有 L4 的 L2 必须挂 L4，incomplete_tag 不再豁免）。
    """
    return _has_l4_under(graph, l2_id)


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
