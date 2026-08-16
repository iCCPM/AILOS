"""In-process tutor runtime — Companion / Teacher / Examiner (TP-19/22).

Examiner selects from Content Engine published QuestionProjection only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from ailos_domain.ai import (
    AICapability,
    AIOrchestrator,
    CapabilityAwareStubRouter,
    StubOcrTool,
)
from ailos_domain.content import ItemSelector, seed_phase1_published_questions
from ailos_domain.events import EventStore
from ailos_domain.fixtures import STUDENT_A_ID, load_student_a
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.tutor import CompanionService, ExaminerService, TeacherService

from ailos_api.content_runtime import get_content_engine
from ailos_api.event_store import get_event_store

_KP_FORMULA = "ALG-QUAD-L4-formula"


@dataclass
class TutorRuntime:
    """Singleton-ish app state: one event store + stub AI for CI/local."""

    store: EventStore = field(default_factory=get_event_store)
    orch: AIOrchestrator = field(init=False)
    teacher: TeacherService = field(init=False)
    examiner: ExaminerService = field(init=False)
    companion: CompanionService = field(init=False)
    selector: ItemSelector = field(init=False)

    def __post_init__(self) -> None:
        graph = load_sz_junior_math_graph()
        router = CapabilityAwareStubRouter(
            responses={
                "dialogue": {
                    "message": (
                        "我在呢。今天要是有点累，我们也可以先只看"
                        "「判别式」里最容易混的那一点。"
                    ),
                    "knowledge_point_ids": [_KP_FORMULA],
                },
                AICapability.OCR_ANALYSIS.value: {
                    "text": "图上是求根公式的讲解草稿",
                    "confidence": 0.92,
                    "knowledge_point_ids": [_KP_FORMULA],
                },
                AICapability.GENERATING.value: {
                    "draft_type": "variant_question",
                    "content_body": "解方程 x² − 4 = 0，写出两根。",
                    "knowledge_point_ids": ["ALG-QUAD-L4-disc"],
                },
            }
        )
        self.orch = AIOrchestrator(
            store=self.store,
            graph=graph,
            model_router=router,
            ocr=StubOcrTool(
                text="图上是求根公式的讲解草稿",
                confidence=0.92,
                knowledge_point_ids=(_KP_FORMULA,),
            ),
            twin_version_in="twin:api-v1",
            producer_context="AI.Tutor",
        )
        # Shared Content Engine store — Examiner and Mistake variants are同源.
        engine = get_content_engine()
        seed_phase1_published_questions(engine.store)
        self.selector = ItemSelector(store=engine.store)
        self.teacher = TeacherService(orch=self.orch)
        self.examiner = ExaminerService(orch=self.orch, selector=self.selector)
        self.companion = CompanionService(orch=self.orch)

    def companion_chat_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        """CompanionChatQuery shape — packages/contracts queries.ts."""
        sid = student_id or STUDENT_A_ID
        student = load_student_a()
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
