"""Knowledge graph — L1–L4 nodes, 7 edge types (T-G1), KP×Skill matrix (T-C1).

LLM must never write graph state. Mastery attaches at L4 (or explicit l2_fallback).
Bloom is an independent matrix dimension — never a KnowledgePoint subtree.
"""

from ailos_domain.knowledge.competency import (
    CompetencyStore,
    CompetencyStoreError,
    MasteryCompetency,
    competency_attachment_grain,
    verified_highest_bloom,
)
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
from ailos_domain.knowledge.grain import (
    GrainResolutionError,
    has_l4_descendant,
    mastery_attachment_grain,
    resolve_attachment_grain,
)
from ailos_domain.knowledge.graph import KnowledgeGraph, KnowledgeGraphError
from ailos_domain.knowledge.models import (
    CANONICAL_EDGE_TYPES,
    EdgeType,
    KnowledgeEdge,
    KnowledgePoint,
    KnowledgePointStatus,
)
from ailos_domain.knowledge.skill import (
    BLOOM_RANK,
    CANONICAL_BLOOM_LEVELS,
    BloomLevel,
    KnowledgePointSkill,
    Skill,
    SkillMatrix,
    SkillMatrixError,
)
from ailos_domain.knowledge.skill_fixtures import (
    EXPECTED_VERIFIED_HIGHEST,
    load_bloom_skill_matrix,
    load_student_a_competency_store,
)

__all__ = [
    "BLOOM_RANK",
    "CANONICAL_BLOOM_LEVELS",
    "CANONICAL_EDGE_TYPES",
    "BloomLevel",
    "CompetencyStore",
    "CompetencyStoreError",
    "EXPECTED_VERIFIED_HIGHEST",
    "EdgeType",
    "KnowledgeEdge",
    "KnowledgeGraph",
    "KnowledgeGraphError",
    "KnowledgePoint",
    "KnowledgePointSkill",
    "KnowledgePointStatus",
    "MasteryCompetency",
    "Skill",
    "SkillMatrix",
    "SkillMatrixError",
    "SubjectNotEnabledForDispatchError",
    "assert_dispatchable",
    "competency_attachment_grain",
    "dispatchable_edges",
    "dispatchable_nodes",
    "is_dispatchable_to",
    "load_bloom_skill_matrix",
    "load_multi_subject_catalog",
    "load_student_a_competency_store",
    "load_sz_junior_math_graph",
    "GrainResolutionError",
    "has_l4_descendant",
    "mastery_attachment_grain",
    "resolve_attachment_grain",
    "verified_highest_bloom",
]
