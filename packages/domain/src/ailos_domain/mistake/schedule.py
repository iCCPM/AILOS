"""Mastery-verification reassessment scheduling via TP-08 FSRS (MISTAKE_ENGINE §5).

Card grain = (student, L4, competency). First review due comes from FSRS — never
a fixed «tomorrow» rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from ailos_domain.forgetting.models import FsrsMemoryState
from ailos_domain.forgetting.service import initial_state
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.mistake.errors import MistakeScheduleError
from ailos_domain.mistake.models import Mistake


@dataclass(frozen=True, slots=True)
class SpacedReassessmentSchedule:
    """FSRS-driven mastery verification slot for a Mistake."""

    student_id: UUID
    knowledge_point_id: str
    competency: str
    grain: str
    fsrs_due_at: datetime
    algorithm_fsrs: str
    mistake_id: UUID

    def to_dict(self) -> dict[str, object]:
        return {
            "student_id": str(self.student_id),
            "knowledge_point_id": self.knowledge_point_id,
            "competency": self.competency,
            "grain": self.grain,
            "fsrs_due_at": self.fsrs_due_at.isoformat(),
            "algorithm_fsrs": self.algorithm_fsrs,
            "mistake_id": str(self.mistake_id),
        }


def schedule_spaced_reassessment(
    mistake: Mistake,
    *,
    graph: KnowledgeGraph,
    fsrs_state: FsrsMemoryState | None = None,
) -> tuple[SpacedReassessmentSchedule, FsrsMemoryState]:
    """Compute first mastery-verification due from FSRS (no fixed next-day)."""
    l4 = mistake.primary_l4_id
    if l4 is None:
        raise MistakeScheduleError("spaced reassessment requires L4 binding")
    state = fsrs_state or initial_state(
        student_id=mistake.student_id,
        knowledge_point_id=l4,
        graph=graph,
        competency=mistake.competency,
    )
    if state.fsrs_due_at is None:
        raise MistakeScheduleError("FSRS card missing fsrs_due_at")
    # Guard: due must come from FSRS payload, not a hard-coded offset.
    schedule = SpacedReassessmentSchedule(
        student_id=mistake.student_id,
        knowledge_point_id=l4,
        competency=state.key.competency,
        grain=state.key.grain,
        fsrs_due_at=state.fsrs_due_at,
        algorithm_fsrs=state.algorithm_fsrs,
        mistake_id=mistake.mistake_id,
    )
    return schedule, state


def due_met(*, fsrs_due_at: datetime, reviewed_at: datetime) -> bool:
    """True iff review happens at/after FSRS due (§8 anti-impersonation)."""
    if fsrs_due_at.tzinfo is None or reviewed_at.tzinfo is None:
        raise MistakeScheduleError("due/reviewed timestamps must be timezone-aware")
    return reviewed_at >= fsrs_due_at
