"""AILOS domain kernel.

Web must not write domain state directly (T-W1).
LLM is never the source of truth for core state.
"""

from ailos_domain.events import (
    EventEnvelope,
    EventMutationError,
    InMemoryEventStore,
    ProjectionState,
    replay,
    replay_twice_consistent,
)
from ailos_domain.fixtures import load_student_a, load_student_b
from ailos_domain.identity import Account
from ailos_domain.knowledge import (
    CANONICAL_EDGE_TYPES,
    EdgeType,
    KnowledgeEdge,
    KnowledgeGraph,
    KnowledgePoint,
    dispatchable_nodes,
    load_multi_subject_catalog,
    load_sz_junior_math_graph,
    mastery_attachment_grain,
)
from ailos_domain.student import (
    RegistrationResult,
    Student,
    StudentProfile,
    StudentStatus,
    SubjectNotEnabledError,
    UnknownTimePolicyError,
    register_student,
)
from ailos_domain.subjects import (
    CONTENT_PACK_SZ_JUNIOR_MATH,
    Stage,
    StudentProfileValidationError,
    Subject,
    TargetExam,
    published_content_packs,
    validate_student_profile_enums,
)

__version__ = "0.1.0"

__all__ = [
    "CANONICAL_EDGE_TYPES",
    "CONTENT_PACK_SZ_JUNIOR_MATH",
    "Account",
    "EdgeType",
    "EventEnvelope",
    "EventMutationError",
    "InMemoryEventStore",
    "KnowledgeEdge",
    "KnowledgeGraph",
    "KnowledgePoint",
    "ProjectionState",
    "RegistrationResult",
    "Stage",
    "Student",
    "StudentProfile",
    "StudentProfileValidationError",
    "StudentStatus",
    "Subject",
    "SubjectNotEnabledError",
    "UnknownTimePolicyError",
    "TargetExam",
    "dispatchable_nodes",
    "load_multi_subject_catalog",
    "load_student_a",
    "load_student_b",
    "load_sz_junior_math_graph",
    "mastery_attachment_grain",
    "published_content_packs",
    "register_student",
    "replay",
    "replay_twice_consistent",
    "validate_student_profile_enums",
]
