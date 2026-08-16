"""LearningTask / StudySession — state machines, events, Completed≠Mastery (TP-14)."""

from ailos_domain.learning.errors import (
    IllegalSessionTransition,
    IllegalTaskTransition,
    LearningError,
    SessionNotOpen,
    SkipNotConfirmed,
    TaskCompletedImmutable,
)
from ailos_domain.learning.models import (
    LearningTask,
    PendingEvidenceProposal,
    SessionRegistry,
    SessionState,
    StudySession,
    TaskRegistry,
    TaskState,
    TaskType,
    TERMINAL_TASK_STATES,
)
from ailos_domain.learning.service import (
    EVENT_STUDY_SESSION_ENDED,
    EVENT_STUDY_SESSION_STARTED,
    EVENT_TASK_ASSIGNED,
    EVENT_TASK_COMPLETED,
    EVENT_TASK_EXPIRED,
    EVENT_TASK_SKIPPED,
    EVENT_TASK_STARTED,
    TASK_SESSION_EVENT_TYPES,
    LearningService,
)
from ailos_domain.learning.state_machine import (
    allowed_targets,
    allowed_transitions,
    assert_transition,
)

__all__ = [
    "EVENT_STUDY_SESSION_ENDED",
    "EVENT_STUDY_SESSION_STARTED",
    "EVENT_TASK_ASSIGNED",
    "EVENT_TASK_COMPLETED",
    "EVENT_TASK_EXPIRED",
    "EVENT_TASK_SKIPPED",
    "EVENT_TASK_STARTED",
    "TASK_SESSION_EVENT_TYPES",
    "TERMINAL_TASK_STATES",
    "IllegalSessionTransition",
    "IllegalTaskTransition",
    "LearningError",
    "LearningService",
    "LearningTask",
    "PendingEvidenceProposal",
    "SessionNotOpen",
    "SessionRegistry",
    "SessionState",
    "SkipNotConfirmed",
    "StudySession",
    "TaskCompletedImmutable",
    "TaskRegistry",
    "TaskState",
    "TaskType",
    "allowed_targets",
    "allowed_transitions",
    "assert_transition",
]
