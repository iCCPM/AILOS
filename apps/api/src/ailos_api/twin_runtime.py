"""Twin / Today / Knowledge-map Query runtime — TP-20/TP-41.

Projects Constraint Drum + CCPM Next Action + Emotion + mastery/portrait
from the TP-41 learning loop (event-replayed state). No golden twin / chain.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from ailos_domain.fixtures import STUDENT_A_ID

from ailos_api.emotion_runtime import get_emotion_service
from ailos_api.knowledge import (
    goal_portrait_query,
    knowledge_map_query,
)
from ailos_api.learning_loop_runtime import (
    get_learning_loop,
    reset_learning_loop,
)
from ailos_api.settings_runtime import get_settings_runtime


class TwinRuntime:
    """Twin UX read model backed by the TP-41 learning loop."""

    def build_twin_projection(self) -> dict[str, Any]:
        return get_learning_loop().project()

    def twin_panel_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        del student_id
        loop = get_learning_loop()
        proj = loop.project()
        student = proj["student"]
        emotion = proj["emotion_state"]
        return {
            "student_profile": student.to_profile_dict(),
            "twin_state": proj["twin_state"],
            "emotion_state": emotion,
            "mastery_states": loop.mastery_states(),
            "mastery_competencies": knowledge_map_query(student)["mastery_competencies"],
            "goal_portrait": goal_portrait_query(
                student,
                anxiety=float(emotion["anxiety"]),
                goal=loop.active_goal(),
            ),
        }

    def today_view_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        del student_id
        proj = get_learning_loop().project()
        student = proj["student"]
        return {
            "student_profile": student.to_profile_dict(),
            "twin_state": proj["twin_state"],
            "emotion_state": proj["emotion_state"],
            "next_action": proj["next_action"],
            "today_extras": proj["today_extras"],
            "active_goal": proj["active_goal"],
            "current_attempt": proj["current_attempt"],
            "last_feedback": proj["last_feedback"],
        }

    def knowledge_map_full_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        sid = student_id or STUDENT_A_ID
        loop = get_learning_loop()
        student = get_settings_runtime().resolve_student(sid)
        emotion = get_emotion_service().get_or_init(student.student_id)
        base = knowledge_map_query(student)
        base["goal_portrait"] = goal_portrait_query(
            student,
            anxiety=float(emotion.anxiety),
            goal=loop.active_goal(),
        )
        base["mastery_states"] = loop.mastery_states()
        return base

    def start_next_action(
        self, *, student_id: UUID, plan_item_id: str | None
    ) -> dict[str, Any]:
        return get_learning_loop().start_next_action(
            student_id=student_id, plan_item_id=plan_item_id
        )


_runtime: TwinRuntime | None = None


def get_twin_runtime() -> TwinRuntime:
    global _runtime
    if _runtime is None:
        _runtime = TwinRuntime()
    return _runtime


def reset_twin_runtime() -> None:
    global _runtime
    _runtime = None
    reset_learning_loop()
