"""LearningTask / StudySession service — events via TP-03 (EVENT_MODEL Task/Session).

T-P3: TaskCompleted never writes Mastery (on_task_completed is a no-op).
TaskSkipped Goal risk↑ only calls TP-11 mark_at_risk — no new risk rules here.
Session duration → TimeOnTask Evidence weight 0; must not drive FSRS/BKT.
Load monitoring emits events only; Attention Constraint is out of scope (TP-14).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.emotion.behavior_bridge import (
    apply_behavior_from_upstream,
    signals_from_session_end,
    signals_from_task_completed,
)
from ailos_domain.emotion.service import EmotionService
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.goal.service import GoalService
from ailos_domain.learning.errors import (
    IllegalSessionTransition,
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
)
from ailos_domain.learning.state_machine import assert_transition
from ailos_domain.mastery.service import on_task_completed
from ailos_domain.student import Student

# EVENT_MODEL §1 Task / Session — do not invent names.
EVENT_TASK_ASSIGNED = "TaskAssigned"
EVENT_TASK_STARTED = "TaskStarted"
EVENT_TASK_COMPLETED = "TaskCompleted"
EVENT_TASK_SKIPPED = "TaskSkipped"
EVENT_TASK_EXPIRED = "TaskExpired"
EVENT_STUDY_SESSION_STARTED = "StudySessionStarted"
EVENT_STUDY_SESSION_ENDED = "StudySessionEnded"

TASK_SESSION_EVENT_TYPES: frozenset[str] = frozenset(
    {
        EVENT_TASK_ASSIGNED,
        EVENT_TASK_STARTED,
        EVENT_TASK_COMPLETED,
        EVENT_TASK_SKIPPED,
        EVENT_TASK_EXPIRED,
        EVENT_STUDY_SESSION_STARTED,
        EVENT_STUDY_SESSION_ENDED,
    }
)


@dataclass
class LearningService:
    """Deterministic Task/Session writes. Events only through append-only store."""

    store: EventStore
    tasks: TaskRegistry = field(default_factory=TaskRegistry)
    sessions: SessionRegistry = field(default_factory=SessionRegistry)
    goal_service: GoalService | None = None
    emotion_service: EmotionService | None = None
    producer_context: str = "learning"

    # --- Task commands --------------------------------------------------------

    def assign(
        self,
        *,
        student: Student,
        task_type: TaskType | str,
        knowledge_point_ids: Sequence[str],
        estimated_minutes: int,
        initial_state: TaskState = TaskState.PLANNED,
        plan_item_id: UUID | None = None,
        goal_id: UUID | None = None,
        title: str = "",
        task_id: UUID | None = None,
        occurred_at: datetime | None = None,
    ) -> LearningTask:
        """Create Task in Planned or Available (EVENT_MODEL TaskAssigned)."""
        if initial_state not in (TaskState.PLANNED, TaskState.AVAILABLE):
            raise LearningError(
                f"assign initial_state must be Planned or Available, got {initial_state!r}"
            )
        now = occurred_at or datetime.now(UTC)
        eid = uuid4()
        task = LearningTask.create(
            student_id=student.student_id,
            task_type=task_type,
            knowledge_point_ids=knowledge_point_ids,
            estimated_minutes=estimated_minutes,
            state=initial_state,
            plan_item_id=plan_item_id,
            goal_id=goal_id,
            title=title,
            task_id=task_id,
            event_id=eid,
            created_at=now,
        )
        self._append(
            event_type=EVENT_TASK_ASSIGNED,
            student_id=student.student_id,
            task_id=task.task_id,
            payload={
                "task_id": str(task.task_id),
                "from_state": None,
                "to_state": task.state.value,
                "type": task.task_type.value,
                "knowledge_point_ids": list(task.knowledge_point_ids),
                "estimated_minutes": task.estimated_minutes,
                "plan_item_id": str(plan_item_id) if plan_item_id else None,
                "goal_id": str(goal_id) if goal_id else None,
            },
            event_id=eid,
            occurred_at=now,
            correlation_id=goal_id,
        )
        self.tasks.put(task)
        return task

    def make_available(
        self,
        task_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> LearningTask:
        """Planned → Available when the time window arrives (still TaskAssigned catalog)."""
        task = self._require_owned(task_id, student)
        return self._transition(
            task,
            TaskState.AVAILABLE,
            EVENT_TASK_ASSIGNED,
            occurred_at=occurred_at,
        )

    def start(
        self,
        task_id: UUID,
        *,
        student: Student,
        open_session: bool = True,
        occurred_at: datetime | None = None,
    ) -> tuple[LearningTask, StudySession | None]:
        """Available → InProgress (TaskStarted); optionally open a StudySession."""
        task = self._require_owned(task_id, student)
        updated = self._transition(
            task,
            TaskState.IN_PROGRESS,
            EVENT_TASK_STARTED,
            occurred_at=occurred_at,
        )
        session: StudySession | None = None
        if open_session:
            session = self.start_session(
                student=student,
                task_id=updated.task_id,
                occurred_at=occurred_at,
            )
        return updated, session

    def complete(
        self,
        task_id: UUID,
        *,
        student: Student,
        mastery_state: Any | None = None,
        occurred_at: datetime | None = None,
    ) -> tuple[LearningTask, PendingEvidenceProposal, Any | None]:
        """InProgress → Completed. Never writes Mastery; returns Evidence proposal entry.

        If ``mastery_state`` is provided, runs TP-09 ``on_task_completed`` (explicit
        no-op) and returns the unchanged state for audit/property tests.
        """
        task = self._require_owned(task_id, student)
        updated = self._transition(
            task,
            TaskState.COMPLETED,
            EVENT_TASK_COMPLETED,
            occurred_at=occurred_at,
            extra_payload={"mastery_touched": False},
        )
        proposal = PendingEvidenceProposal(
            task_id=updated.task_id,
            student_id=updated.student_id,
            knowledge_point_ids=updated.knowledge_point_ids,
            source_event_id=updated.last_event_id,
        )
        after_mastery = on_task_completed(mastery_state) if mastery_state is not None else None
        # TP-20: 会话/任务完成 → emotion-rule 自动写入
        apply_behavior_from_upstream(
            self.emotion_service,
            student.student_id,
            signals=signals_from_task_completed(updated.task_type),
            behavior_event_ids=[updated.last_event_id],
        )
        return updated, proposal, after_mastery

    def skip(
        self,
        task_id: UUID,
        *,
        student: Student,
        confirmed: bool = False,
        mark_goal_at_risk: bool = True,
        occurred_at: datetime | None = None,
    ) -> LearningTask:
        """Available/InProgress → Skipped. Unconfirmed skip does not land terminal state.

        Goal risk↑ only via TP-11 ``mark_at_risk`` (force=True); no new risk rules.
        """
        if not confirmed:
            raise SkipNotConfirmed(
                "skip requires explicit confirmation (STATE_MACHINES §2); "
                "unconfirmed skip must not reach Skipped"
            )
        task = self._require_owned(task_id, student)
        updated = self._transition(
            task,
            TaskState.SKIPPED,
            EVENT_TASK_SKIPPED,
            occurred_at=occurred_at,
            skip_confirmed=True,
            extra_payload={"confirmed": True},
        )
        if (
            mark_goal_at_risk
            and updated.goal_id is not None
            and self.goal_service is not None
        ):
            self.goal_service.mark_at_risk(
                updated.goal_id,
                student=student,
                context={"reason": "TaskSkipped", "task_id": str(updated.task_id)},
                force=True,
                occurred_at=occurred_at,
            )
        return updated

    def expire(
        self,
        task_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> LearningTask:
        """Available/InProgress → Expired."""
        task = self._require_owned(task_id, student)
        return self._transition(
            task,
            TaskState.EXPIRED,
            EVENT_TASK_EXPIRED,
            occurred_at=occurred_at,
        )

    def create_for_repractice(
        self,
        completed_task_id: UUID,
        *,
        student: Student,
        occurred_at: datetime | None = None,
    ) -> LearningTask:
        """Completed must not resurrect — re-practice = new Task (STATE_MACHINES §2)."""
        old = self._require_owned(completed_task_id, student)
        if old.state is not TaskState.COMPLETED:
            raise LearningError(
                f"create_for_repractice requires Completed task, got {old.state.value}"
            )
        return self.assign(
            student=student,
            task_type=old.task_type,
            knowledge_point_ids=old.knowledge_point_ids,
            estimated_minutes=old.estimated_minutes,
            initial_state=TaskState.AVAILABLE,
            plan_item_id=old.plan_item_id,
            goal_id=old.goal_id,
            title=old.title,
            occurred_at=occurred_at,
        )

    # --- Session commands -----------------------------------------------------

    def start_session(
        self,
        *,
        student: Student,
        task_id: UUID | None = None,
        load_signals: Sequence[Mapping[str, Any]] | None = None,
        session_id: UUID | None = None,
        occurred_at: datetime | None = None,
    ) -> StudySession:
        """Open StudySession (StudySessionStarted). Load signals are event payload only."""
        now = occurred_at or datetime.now(UTC)
        eid = uuid4()
        sid = session_id or uuid4()
        signals = tuple(dict(s) for s in (load_signals or ()))
        session = StudySession(
            session_id=sid,
            student_id=student.student_id,
            state=SessionState.OPEN,
            started_at=now,
            ended_at=None,
            task_id=task_id,
            load_signals=signals,
            last_event_id=eid,
        )
        self._append(
            event_type=EVENT_STUDY_SESSION_STARTED,
            student_id=student.student_id,
            task_id=task_id,
            session_id=sid,
            payload={
                "session_id": str(sid),
                "task_id": str(task_id) if task_id else None,
                "load_signals": [dict(s) for s in signals],
                "state": SessionState.OPEN.value,
            },
            event_id=eid,
            occurred_at=now,
        )
        self.sessions.put(session)
        return session

    def record_load_signal(
        self,
        session_id: UUID,
        *,
        student: Student,
        signal: Mapping[str, Any],
        occurred_at: datetime | None = None,
    ) -> StudySession:
        """Load monitoring: append signal + emit StudySessionStarted-style payload event.

        Attention Constraint evaluation is explicitly out of TP-14 scope — events only.
        """
        session = self._require_session_owned(session_id, student)
        if session.state is not SessionState.OPEN:
            raise SessionNotOpen("load signals only on open sessions")
        now = occurred_at or datetime.now(UTC)
        eid = uuid4()
        new_signals = session.load_signals + (dict(signal),)
        self._append(
            event_type=EVENT_STUDY_SESSION_STARTED,
            student_id=student.student_id,
            task_id=session.task_id,
            session_id=session.session_id,
            payload={
                "session_id": str(session.session_id),
                "task_id": str(session.task_id) if session.task_id else None,
                "load_signals": [dict(s) for s in new_signals],
                "load_signal_only": True,
                "state": SessionState.OPEN.value,
            },
            event_id=eid,
            occurred_at=now,
            causation_id=session.last_event_id,
        )
        updated = StudySession(
            session_id=session.session_id,
            student_id=session.student_id,
            state=SessionState.OPEN,
            started_at=session.started_at,
            ended_at=None,
            task_id=session.task_id,
            load_signals=new_signals,
            last_event_id=eid,
            duration_minutes=None,
        )
        self.sessions.put(updated)
        return updated

    def end_session(
        self,
        session_id: UUID,
        *,
        student: Student,
        load_signals: Sequence[Mapping[str, Any]] | None = None,
        occurred_at: datetime | None = None,
    ) -> tuple[StudySession, dict[str, Any]]:
        """Close StudySession (StudySessionEnded). Returns TimeOnTask proposal stub.

        Duration is TimeOnTask (weight 0 per TP-07); callers must not feed it to
        FSRS/BKT — gates already refuse; this TP proves linkage via tests.
        """
        session = self._require_session_owned(session_id, student)
        if session.state is not SessionState.OPEN:
            raise IllegalSessionTransition(
                f"cannot end session in state {session.state.value}"
            )
        now = occurred_at or datetime.now(UTC)
        duration = (now - session.started_at).total_seconds() / 60.0
        signals = session.load_signals + tuple(dict(s) for s in (load_signals or ()))
        eid = uuid4()
        self._append(
            event_type=EVENT_STUDY_SESSION_ENDED,
            student_id=student.student_id,
            task_id=session.task_id,
            session_id=session.session_id,
            payload={
                "session_id": str(session.session_id),
                "task_id": str(session.task_id) if session.task_id else None,
                "duration_minutes": duration,
                "load_signals": [dict(s) for s in signals],
                "state": SessionState.CLOSED.value,
                "evidence_type_hint": "TimeOnTask",
                "mastery_weight": 0.0,
            },
            event_id=eid,
            occurred_at=now,
            causation_id=session.last_event_id,
        )
        closed = StudySession(
            session_id=session.session_id,
            student_id=session.student_id,
            state=SessionState.CLOSED,
            started_at=session.started_at,
            ended_at=now,
            task_id=session.task_id,
            load_signals=signals,
            last_event_id=eid,
            duration_minutes=duration,
        )
        self.sessions.put(closed)
        time_on_task_proposal = {
            "evidence_type": "TimeOnTask",
            "weight": 0.0,
            "session_id": str(closed.session_id),
            "source_event_id": str(eid),
            "duration_minutes": duration,
            "student_id": str(student.student_id),
            "must_not_drive_mastery": True,
        }
        # TP-20: 短会话 → boredom 规则自动写入
        apply_behavior_from_upstream(
            self.emotion_service,
            student.student_id,
            signals=signals_from_session_end(duration),
            behavior_event_ids=[eid],
        )
        return closed, time_on_task_proposal

    # --- internals ------------------------------------------------------------

    def _transition(
        self,
        task: LearningTask,
        to_state: TaskState,
        event_type: str,
        *,
        occurred_at: datetime | None,
        skip_confirmed: bool | None = None,
        extra_payload: Mapping[str, Any] | None = None,
    ) -> LearningTask:
        if task.state is TaskState.COMPLETED and to_state is not TaskState.COMPLETED:
            raise TaskCompletedImmutable(
                "Completed task must not resurrect; create a new Task for re-practice"
            )
        assert_transition(task.state.value, to_state.value)
        now = occurred_at or datetime.now(UTC)
        eid = uuid4()
        payload: dict[str, Any] = {
            "task_id": str(task.task_id),
            "from_state": task.state.value,
            "to_state": to_state.value,
            "type": task.task_type.value,
            "knowledge_point_ids": list(task.knowledge_point_ids),
        }
        if extra_payload:
            payload.update(dict(extra_payload))
        self._append(
            event_type=event_type,
            student_id=task.student_id,
            task_id=task.task_id,
            payload=payload,
            event_id=eid,
            occurred_at=now,
            correlation_id=task.goal_id,
        )
        updated = task.with_state(
            to_state,
            event_id=eid,
            updated_at=now,
            skip_confirmed=skip_confirmed,
        )
        self.tasks.put(updated)
        return updated

    def _append(
        self,
        *,
        event_type: str,
        student_id: UUID,
        payload: Mapping[str, Any],
        event_id: UUID,
        occurred_at: datetime,
        task_id: UUID | None = None,
        session_id: UUID | None = None,
        causation_id: UUID | None = None,
        correlation_id: UUID | None = None,
    ) -> EventEnvelope:
        if event_type not in TASK_SESSION_EVENT_TYPES:
            raise LearningError(f"non-catalog event_type {event_type!r}")
        event = EventEnvelope.create(
            event_type=event_type,
            student_id=student_id,
            producer_context=self.producer_context,
            payload=payload,
            event_id=event_id,
            occurred_at=occurred_at,
            task_id=task_id,
            session_id=session_id,
            causation_id=causation_id,
            correlation_id=correlation_id,
        )
        self.store.append(event)
        return event

    def _require_owned(self, task_id: UUID, student: Student) -> LearningTask:
        task = self.tasks.require(task_id)
        if task.student_id != student.student_id:
            raise LearningError("student_id mismatch")
        return task

    def _require_session_owned(
        self, session_id: UUID, student: Student
    ) -> StudySession:
        session = self.sessions.require(session_id)
        if session.student_id != student.student_id:
            raise LearningError("student_id mismatch")
        return session
