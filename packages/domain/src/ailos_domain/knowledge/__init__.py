"""Knowledge graph — L1–L4 nodes and 7 edge types (T-G1).

LLM must never write graph state. Mastery attaches at L4 (or explicit l2_fallback).
"""

from ailos_domain.knowledge.dispatch import (
    SubjectNotEnabledForDispatchError,
    assert_dispatchable,
    dispatchable_edges,
    dispatchable_nodes,
    is_dispatchable_to,
)
from ailos_domain.knowledge.fixtures import (
    load_multi_subject_catalog,
    load_sz_junior_math_graph,
)
from ailos_domain.knowledge.grain import mastery_attachment_grain
from ailos_domain.knowledge.graph import KnowledgeGraph, KnowledgeGraphError
from ailos_domain.knowledge.models import (
    CANONICAL_EDGE_TYPES,
    EdgeType,
    KnowledgeEdge,
    KnowledgePoint,
    KnowledgePointStatus,
)

__all__ = [
    "CANONICAL_EDGE_TYPES",
    "EdgeType",
    "KnowledgeEdge",
    "KnowledgeGraph",
    "KnowledgeGraphError",
    "KnowledgePoint",
    "KnowledgePointStatus",
    "SubjectNotEnabledForDispatchError",
    "assert_dispatchable",
    "dispatchable_edges",
    "dispatchable_nodes",
    "is_dispatchable_to",
    "load_multi_subject_catalog",
    "load_sz_junior_math_graph",
    "mastery_attachment_grain",
]
