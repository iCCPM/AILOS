"""In-process tutor runtime — Companion / Teacher / Examiner (TP-19/22/28).

Examiner selects from Content Engine published QuestionProjection only.
Model routing is owned by SettingsRuntime (TP-28); CI remains stub-only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from ailos_domain.ai import AIOrchestrator, StubOcrTool
from ailos_domain.content import ItemSelector, seed_phase1_published_questions
from ailos_domain.events import EventStore
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.tutor import CompanionService, ExaminerService, TeacherService

from ailos_api.content_runtime import get_content_engine
from ailos_api.event_store import get_event_store
from ailos_api.settings_runtime import get_settings_runtime

_KP_FORMULA = "ALG-QUAD-L4-formula"


@dataclass
class TutorRuntime:
    """Singleton-ish app state: one event store + configurable stub AI for CI/local."""

    store: EventStore = field(default_factory=get_event_store)
    orch: AIOrchestrator = field(init=False)
    teacher: TeacherService = field(init=False)
    examiner: ExaminerService = field(init=False)
    companion: CompanionService = field(init=False)
    selector: ItemSelector = field(init=False)

    def __post_init__(self) -> None:
        graph = load_sz_junior_math_graph()
        settings = get_settings_runtime()
        self.orch = AIOrchestrator(
            store=self.store,
            graph=graph,
            model_router=settings.router,
            ocr=StubOcrTool(
                text="图上是求根公式的讲解草稿",
                confidence=0.92,
                knowledge_point_ids=(_KP_FORMULA,),
            ),
            twin_version_in="twin:api-v1",
            producer_context="AI.Tutor",
        )
        engine = get_content_engine()
        seed_phase1_published_questions(engine.store)
        self.selector = ItemSelector(store=engine.store)
        self.teacher = TeacherService(orch=self.orch)
        self.examiner = ExaminerService(orch=self.orch, selector=self.selector)
        self.companion = CompanionService(orch=self.orch)

    def companion_chat_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        """CompanionChatQuery shape — packages/contracts queries.ts."""
        sid = student_id or STUDENT_A_ID
        student = get_settings_runtime().resolve_student(sid)
        interactions: list[dict[str, Any]] = []
        for event in self.store.list_for_student(sid):
            if event.event_type != "AIInteractionCreated":
                continue
            record = event.to_record()
            payload = dict(record.get("payload") or {})
            raw = payload.get("raw_output") or payload.get("ai_raw") or {}
            text = ""
            if isinstance(raw, dict):
                for key in ("message", "explanation", "text"):
                    val = raw.get(key)
                    if isinstance(val, str) and val.strip():
                        text = val.strip()
                        break
            elif isinstance(raw, str):
                text = raw
            role = str(payload.get("role") or "Companion")
            speaker = "student" if role.lower() == "student" else "redmancy"
            record["payload"] = {
                **payload,
                "role": role,
                "speaker": speaker,
                "text": text or str(payload.get("text") or ""),
            }
            interactions.append(record)
        return {
            "student_profile": student.to_profile_dict(),
            "interactions": interactions,
        }


_RUNTIME: TutorRuntime | None = None


def get_tutor_runtime() -> TutorRuntime:
    global _RUNTIME
    if _RUNTIME is None:
        _RUNTIME = TutorRuntime()
    return _RUNTIME


def reset_tutor_runtime() -> TutorRuntime:
    global _RUNTIME
    _RUNTIME = TutorRuntime()
    return _RUNTIME
