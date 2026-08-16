"""Twin / Today / Knowledge-map Query runtime — TP-20 mock→API.

Projects Constraint Drum + CCPM Next Action + Emotion + mastery/portrait.
Field names match packages/contracts (TodayViewQuery / TwinPanelQuery / KnowledgeMapQuery).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from ailos_domain.constraint import ConstraintEngine, golden_chain, golden_twin_input
from ailos_domain.constraint.fixtures import (
    GOLDEN_AS_OF,
    GOLDEN_FORGETTING_KP,
    GOLDEN_GOAL_ID,
    GOLDEN_TWIN_VERSION,
)
from ailos_domain.emotion import EmotionService
from ailos_domain.events import EventStore
from ailos_domain.fixtures import STUDENT_A_ID, load_student_a
from ailos_domain.forgetting.models import (
    ALGORITHM_FSRS,
    DEFAULT_FSRS_COMPETENCY,
    FsrsCardKey,
    FsrsMemoryState,
)
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning import (
    allocate_buffers,
    build_plan_items,
    evaluate_school_priority,
    list_due_cards,
)
from ailos_domain.planning.next_action import (
    buffer_summaries_for_twin,
    project_next_action_decision,
)
from ailos_domain.time.occupancy import OccupancySource
from ailos_domain.time.profile import DeclaredWindow, total_available_minutes

from ailos_api.emotion_runtime import get_emotion_service
from ailos_api.event_store import get_event_store
from ailos_api.knowledge import (
    goal_portrait_query,
    knowledge_map_query,
    mastery_states_for_twin,
)
from ailos_api.school_runtime import get_school_runtime

_TODAY_EXTRAS: dict[str, Any] = {
    "daily_quotes": [
        {"id": "q1", "text": "今天不用一次爬完山，走稳这一小步就很好。"},
        {"id": "q2", "text": "记混了也没关系，我们一起把容易混的地方慢慢分清。"},
        {"id": "q3", "text": "休息一下也是学习的一部分，回来我们接着。"},
    ],
    "task_progress": {
        "completed": 2,
        "total": 4,
        "disclaimer_zh": "这是今日任务的完成情况，不是掌握程度。",
    },
    "weekly_summary": {
        "newly_lit_skills": 2,
        "mistakes_closed": 1,
        "next_week_direction_zh": "下周继续轻轻巩固「判别式」，再顺手带一点应用题语感。",
    },
}


@dataclass
class TwinRuntime:
    """In-memory Twin UX read model + StartNextAction ack."""

    store: EventStore = field(default_factory=get_event_store)
    started_plan_item_ids: list[str] = field(default_factory=list)
    _as_of: datetime = GOLDEN_AS_OF

    def emotion(self) -> EmotionService:
        return get_emotion_service()

    def _due_fsrs(self) -> tuple[FsrsMemoryState, ...]:
        return (
            FsrsMemoryState(
                key=FsrsCardKey(
                    student_id=STUDENT_A_ID,
                    knowledge_point_id=GOLDEN_FORGETTING_KP,
                    competency=DEFAULT_FSRS_COMPETENCY,
                    grain="l4",
                ),
                stability_days=2.0,
                difficulty=5.4,
                retrievability=0.15,
                fsrs_due_at=self._as_of - timedelta(hours=1),
                last_rating=2,
                last_review_at=self._as_of - timedelta(days=1),
                algorithm_fsrs=ALGORITHM_FSRS,
                card_payload={},
            ),
        )

    def _windows(self) -> tuple[DeclaredWindow, ...]:
        base = self._as_of + timedelta(days=1)
        return tuple(
            DeclaredWindow(
                start=base + timedelta(days=d),
                end=base + timedelta(days=d, hours=4),
                source="weekly",
            )
            for d in range(7)
        )

    def build_twin_projection(self) -> dict[str, Any]:
        """Constraint + CCPM next action + buffers (red forgetting → Recall only)."""
        student = load_student_a()
        graph = load_sz_junior_math_graph()
        twin_in = golden_twin_input()
        chain = golden_chain()
        engine = ConstraintEngine(store=self.store)
        snap_result = engine.identify(twin_in, graph=graph, chain=chain)
        snap = snap_result.snapshot
        drum = next((c for c in snap.instances if c.is_drum), None)

        windows = self._windows()
        weekly = total_available_minutes(windows)
        school_rt = get_school_runtime()
        school_occupancies = school_rt.school_occupancies(student.student_id)
        school_decision = evaluate_school_priority(
            school_occupancies, now=self._as_of
        )
        # Force Forgetting buffer Red (consumption > 2/3) — AC 红缓冲不推无关新课
        buffers = allocate_buffers(
            weekly_available_minutes=weekly,
            forgetting_due_minutes=30,
            planned_mastery={"forgetting": 0.75},
            actual_mastery={"forgetting": 0.48},
            exam_occupancies=tuple(
                o
                for o in school_occupancies
                if o.source == OccupancySource.EXAM_SCHEDULE
            ),
            now=self._as_of,
        )
        due = list_due_cards(self._due_fsrs(), now=self._as_of)
        emotion = self.emotion().get_or_init(student.student_id, at=self._as_of)
        items = build_plan_items(
            chain,
            buffers,
            due_cards=due,
            school=school_decision,
            exam_related_kp_ids=frozenset(),
            include_chain_learn=True,
        )
        decision = project_next_action_decision(
            items,
            buffers=buffers,
            drum=drum,
            hint=snap.next_action,
            suppress_new_on_red=True,
        )
        twin_state = {
            "twin_version": GOLDEN_TWIN_VERSION,
            "student_id": str(student.student_id),
            "goal_id": str(GOLDEN_GOAL_ID),
            "drum_constraint_id": snap.drum_constraint_id,
            "taken_at": self._as_of.isoformat().replace("+00:00", "Z"),
            "payload": {
                "constraint": drum.to_dict() if drum else None,
                "buffers": buffer_summaries_for_twin(buffers),
                "decision": decision,
            },
            "rebuilt_from_event_id": str(snap_result.event.event_id),
        }
        return {
            "student": student,
            "twin_state": twin_state,
            "emotion_state": emotion.to_dict(),
            "next_action": decision,
            "buffers": buffers,
            "items": items,
            "drum": drum,
        }

    def twin_panel_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        del student_id  # Phase 1: student A only
        proj = self.build_twin_projection()
        student = proj["student"]
        emotion = proj["emotion_state"]
        return {
            "student_profile": student.to_profile_dict(),
            "twin_state": proj["twin_state"],
            "emotion_state": emotion,
            "mastery_states": mastery_states_for_twin(student),
            "mastery_competencies": knowledge_map_query(student)["mastery_competencies"],
            "goal_portrait": goal_portrait_query(
                student, anxiety=float(emotion["anxiety"])
            ),
        }

    def today_view_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        del student_id
        proj = self.build_twin_projection()
        student = proj["student"]
        return {
            "student_profile": student.to_profile_dict(),
            "twin_state": proj["twin_state"],
            "emotion_state": proj["emotion_state"],
            "next_action": proj["next_action"],
            "today_extras": dict(_TODAY_EXTRAS),
        }

    def knowledge_map_full_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        del student_id
        student = load_student_a()
        emotion = self.emotion().get_or_init(student.student_id)
        base = knowledge_map_query(student)
        base["goal_portrait"] = goal_portrait_query(
            student, anxiety=float(emotion.anxiety)
        )
        base["mastery_states"] = mastery_states_for_twin(student)
        return base

    def start_next_action(
        self, *, student_id: UUID, plan_item_id: str | None
    ) -> dict[str, Any]:
        proj = self.build_twin_projection()
        decision = proj["next_action"]
        chosen = plan_item_id or (decision.get("plan_item_id") if decision else None)
        if chosen:
            self.started_plan_item_ids.append(str(chosen))
        return {
            "started": True,
            "plan_item_id": chosen,
            "next_action": decision,
            "mastery_touched": False,
            "started_count": len(self.started_plan_item_ids),
        }


_runtime: TwinRuntime | None = None


def get_twin_runtime() -> TwinRuntime:
    global _runtime
    if _runtime is None:
        _runtime = TwinRuntime()
    return _runtime


def reset_twin_runtime() -> None:
    global _runtime
    _runtime = None
