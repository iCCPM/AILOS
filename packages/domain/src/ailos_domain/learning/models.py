"""LearningTask / StudySession — DOMAIN_MODEL §2.8/§2.9 + STATE_MACHINES §2.

Completed does not write Mastery (T-P3). Re-practice creates a new Task.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.learning.errors import LearningError


class TaskState(StrEnum):
    """STATE_MACHINES §2 LearningTask lifecycle."""

    PLANNED = "Planned"
    AVAILABLE = "Available"
    IN_PROGRESS = "InProgress"
    COMPLETED = "Completed"
    SKIPPED = "Skipped"
    EXPIRED = "Expired"


class TaskType(StrEnum):
    """DOMAIN_MODEL §2.8 executable unit kinds."""

    RECALL = "Recall"
    NEW = "New"
    TRANSFER = "Transfer"
    REASSESSMENT = "Reassessment"
    MISTAKE_REVIEW = "MistakeReview"


class SessionState(StrEnum):
    """StudySession open/close — EVENT_MODEL StudySessionStarted/Ended."""

    OPEN = "Open"
    CLOSED = "Closed"


TERMINAL_TASK_STATES: frozenset[str] = frozenset(
    {
        TaskState.COMPLETED.value,
        TaskState.SKIPPED.value,
        TaskState.EXPIRED.value,
    }
)


@dataclass(frozen=True, slots=True)
class PendingEvidenceProposal:
    """TaskCompleted may only open an assessment Evidence proposal entry.

    Never a Mastery write path — callers must run EvidencePipeline.propose
    separately; this object is the typed hand-off (EVENT_MODEL §3.1).
    """

    task_id: UUID
    student_id: UUID
    knowledge_point_ids: tuple[str, ...]
    source_event_id: UUID
    suggested_competency: str = "apply"
    note: str = "awaiting assessment Evidence; TaskCompleted must not update Mastery"

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": str(self.task_id),
            "student_id": str(self.student_id),
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "source_event_id": str(self.source_event_id),
            "suggested_competency": self.suggested_competency,
            "note": self.note,
        }


@dataclass(slots=True)
class LearningTask:
    """Executable learning unit — DOMAIN §2.8."""

    task_id: UUID
    student_id: UUID
    task_type: TaskType
    state: TaskState
    knowledge_point_ids: tuple[str, ...]
    estimated_minutes: int
    plan_item_id: UUID | None
    goal_id: UUID | None
    created_at: datetime
    updated_at: datetime
    last_event_id: UUID
    skip_confirmed: bool = False
    title: str = ""

    def __post_init__(self) -> None:
        self.knowledge_point_ids = tuple(self.knowledge_point_ids)
        if not self.knowledge_point_ids:
            raise LearningError("knowledge_point_ids must be non-empty (T-P2)")
        if self.estimated_minutes < 0:
            raise LearningError("estimated_minutes must be >= 0")
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise LearningError("timestamps must be timezone-aware")

    @property
    def is_terminal(self) -> bool:
        return self.state.value in TERMINAL_TASK_STATES

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": str(self.task_id),
            "student_id": str(self.student_id),
            "type": self.task_type.value,
            "state": self.state.value,
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "estimated_minutes": self.estimated_minutes,
            "plan_item_id": str(self.plan_item_id) if self.plan_item_id else None,
            "goal_id": str(self.goal_id) if self.goal_id else None,
            "skip_confirmed": self.skip_confirmed,
            "title": self.title,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_event_id": str(self.last_event_id),
        }

    def with_state(
        self,
        state: TaskState,
        *,
        event_id: UUID,
        updated_at: datetime | None = None,
        skip_confirmed: bool | None = None,
    ) -> LearningTask:
        return LearningTask(
            task_id=self.task_id,
            student_id=self.student_id,
            task_type=self.task_type,
            state=state,
            knowledge_point_ids=self.knowledge_point_ids,
            estimated_minutes=self.estimated_minutes,
            plan_item_id=self.plan_item_id,
            goal_id=self.goal_id,
            created_at=self.created_at,
            updated_at=updated_at or datetime.now(UTC),
            last_event_id=event_id,
            skip_confirmed=(
                self.skip_confirmed if skip_confirmed is None else skip_confirmed
            ),
            title=self.title,
        )

    @staticmethod
    def create(
        *,
        student_id: UUID,
        task_type: TaskType | str,
        knowledge_point_ids: Sequence[str],
        estimated_minutes: int,
        state: TaskState = TaskState.PLANNED,
        plan_item_id: UUID | None = None,
        goal_id: UUID | None = None,
        title: str = "",
        task_id: UUID | None = None,
        event_id: UUID | None = None,
        created_at: datetime | None = None,
    ) -> LearningTask:
        now = created_at or datetime.now(UTC)
        tt = task_type if isinstance(task_type, TaskType) else TaskType(task_type)
        return LearningTask(
            task_id=task_id or uuid4(),
            student_id=student_id,
            task_type=tt,
            state=state,
            knowledge_point_ids=tuple(knowledge_point_ids),
            estimated_minutes=estimated_minutes,
            plan_item_id=plan_item_id,
            goal_id=goal_id,
            created_at=now,
            updated_at=now,
            last_event_id=event_id or uuid4(),
            title=title,
        )


@dataclass(slots=True)
class StudySession:
    """Time-boxed study process — DOMAIN §2.9. Duration weight for Mastery is 0."""

    session_id: UUID
    student_id: UUID
    state: SessionState
    started_at: datetime
    ended_at: datetime | None
    task_id: UUID | None
    load_signals: tuple[Mapping[str, Any], ...]
    last_event_id: UUID
    duration_minutes: float | None = None

    def __post_init__(self) -> None:
        self.load_signals = tuple(dict(s) for s in self.load_signals)
        if self.started_at.tzinfo is None:
            raise LearningError("started_at must be timezone-aware")
        if self.ended_at is not None and self.ended_at.tzinfo is None:
            raise LearningError("ended_at must be timezone-aware")

    @property
    def is_open(self) -> bool:
        return self.state is SessionState.OPEN

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": str(self.session_id),
            "student_id": str(self.student_id),
            "state": self.state.value,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "task_id": str(self.task_id) if self.task_id else None,
            "load_signals": [dict(s) for s in self.load_signals],
            "duration_minutes": self.duration_minutes,
            "last_event_id": str(self.last_event_id),
        }


@dataclass
class TaskRegistry:
    _by_id: dict[UUID, LearningTask] = field(default_factory=dict)

    def put(self, task: LearningTask) -> None:
        self._by_id[task.task_id] = task

    def get(self, task_id: UUID) -> LearningTask | None:
        return self._by_id.get(task_id)

    def require(self, task_id: UUID) -> LearningTask:
        task = self.get(task_id)
        if task is None:
            raise LearningError(f"unknown task_id {task_id}")
        return task

    def all(self) -> tuple[LearningTask, ...]:
        return tuple(self._by_id.values())


@dataclass
class SessionRegistry:
    _by_id: dict[UUID, StudySession] = field(default_factory=dict)

    def put(self, session: StudySession) -> None:
        self._by_id[session.session_id] = session

    def get(self, session_id: UUID) -> StudySession | None:
        return self._by_id.get(session_id)

    def require(self, session_id: UUID) -> StudySession:
        session = self.get(session_id)
        if session is None:
            raise LearningError(f"unknown session_id {session_id}")
        return session

    def all(self) -> tuple[StudySession, ...]:
        return tuple(self._by_id.values())
