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
from ailos_domain.student import (
    RegistrationResult,
    Student,
    StudentProfile,
    StudentStatus,
    SubjectNotEnabledError,
    register_student,
)
from ailos_domain.subjects import (
    CONTENT_PACK_SZ_JUNIOR_MATH,
    Stage,
    Subject,
    TargetExam,
)

__version__ = "0.1.0"

__all__ = [
    "CONTENT_PACK_SZ_JUNIOR_MATH",
    "Account",
    "EventEnvelope",
    "EventMutationError",
    "InMemoryEventStore",
    "ProjectionState",
    "RegistrationResult",
    "Stage",
    "Student",
    "StudentProfile",
    "StudentStatus",
    "Subject",
    "SubjectNotEnabledError",
    "TargetExam",
    "load_student_a",
    "load_student_b",
    "register_student",
    "replay",
    "replay_twice_consistent",
]
