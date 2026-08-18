"""In-process Mistake runtime — OCR / book query / OpenMistake (TP-22).

Shares Content Engine published store with Examiner (题库读模型合流).
CI OCR is always StubOcrTool (no paddleocr dependency).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ailos_domain.ai import StubOcrTool, resolve_ocr_tool
from ailos_domain.content import ItemSelector
from ailos_domain.events import EventStore
from ailos_domain.evidence import EvidencePipeline
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.mistake import Mistake, MistakeService, MistakeState
from ailos_domain.mistake.taxonomy import ErrorType, RootFamily

from ailos_api.content_runtime import get_content_engine
from ailos_api.emotion_runtime import get_emotion_service
from ailos_api.event_store import get_event_store
from ailos_api.settings_runtime import get_settings_runtime

_M1 = UUID("22222222-2222-4222-8222-222222222201")
_M2 = UUID("22222222-2222-4222-8222-222222222202")
_M3 = UUID("22222222-2222-4222-8222-222222222203")
_E1 = UUID("33333333-3333-4333-8333-333333333301")
_E2 = UUID("33333333-3333-4333-8333-333333333302")
_E3 = UUID("33333333-3333-4333-8333-333333333303")
_T0 = datetime(2026, 8, 16, 14, 0, tzinfo=UTC)


def _contract_mistake(d: dict[str, Any]) -> dict[str, Any]:
    """DATABASE_SCHEMA §7 / contracts Mistake keys only."""
    return {
        "id": d["id"],
        "student_id": d["student_id"],
        "source_attempt_id": d["source_attempt_id"],
        "image_ref": d["image_ref"],
        "ocr_text": d["ocr_text"],
        "error_type": d["error_type"],
        "root_family": d["root_family"],
        "kp_ids": d["kp_ids"],
        "state": d["state"],
        "pattern_id": d["pattern_id"],
        "last_event_id": d["last_event_id"],
    }


@dataclass
class MistakeRuntime:
    store: EventStore = field(default_factory=get_event_store)
    service: MistakeService = field(init=False)
    selector: ItemSelector = field(init=False)

    def __post_init__(self) -> None:
        graph = load_sz_junior_math_graph()
        engine = get_content_engine()
        self.selector = ItemSelector(store=engine.store)
        pipe = EvidencePipeline(store=self.store, graph=graph)
        # CI/pytest → Stub via resolve_ocr_tool; runtime AILOS_OCR=paddle → Paddle.
        ocr = resolve_ocr_tool(
            stub=StubOcrTool(
                text="Δ = b² − 4ac，我写成了 b² + 4ac",
                confidence=0.92,
            ),
        )
        self.service = MistakeService(
            store=self.store,
            graph=graph,
            evidence=pipe,
            emotion_service=get_emotion_service(),
            selector=self.selector,
            ocr=ocr,
        )
        from ailos_api.bootstrap import should_seed_runtime_demos

        if should_seed_runtime_demos():
            self._seed_demo_mistakes()

    def _seed_demo_mistakes(self) -> None:
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        svc = self.service
        m1 = svc.create(
            student=student,
            mistake_id=_M1,
            occurred_at=_T0,
            source_attempt_id=UUID("22222222-2222-4222-8222-222222222210"),
        )
        m1 = svc.mark_ocr_done(
            m1.mistake_id,
            student=student,
            ocr_text="Δ = b² − 4ac，我写成了 b² + 4ac",
            occurred_at=_T0,
        )
        m1 = svc.commit_classification(
            m1.mistake_id,
            student=student,
            error_type=ErrorType.KNOWLEDGE.value,
            kp_ids=["ALG-QUAD-L4-disc"],
            confidence=0.9,
            occurred_at=_T0,
        )
        svc.registry.put(m1.with_updates(event_id=_E1, updated_at=_T0))

        m2 = svc.create(
            student=student,
            mistake_id=_M2,
            image_ref="homework/photo-001.jpg",
            occurred_at=_T0,
        )
        m2 = svc.mark_ocr_done(
            m2.mistake_id,
            student=student,
            ocr_text="求根时分子漏了负号",
            occurred_at=_T0,
        )
        m2 = svc.commit_classification(
            m2.mistake_id,
            student=student,
            error_type=ErrorType.CARELESS.value,
            kp_ids=["ALG-QUAD-L4-formula"],
            confidence=0.88,
            occurred_at=_T0,
        )
        m2, _ = svc.schedule_variant(
            m2.mistake_id,
            student=student,
            occurred_at=_T0,
            competency="apply",
        )
        svc.registry.put(m2.with_updates(event_id=_E2, updated_at=_T0))

        # Display-only Resolved fixture (gate already proven in domain tests).
        svc.registry.put(
            Mistake(
                mistake_id=_M3,
                student_id=student.student_id,
                state=MistakeState.RESOLVED,
                created_at=_T0,
                updated_at=_T0,
                last_event_id=_E3,
                source_attempt_id=UUID("22222222-2222-4222-8222-222222222211"),
                ocr_text="已再评通过，闭环完成",
                error_type=ErrorType.CALCULATION,
                root_family=RootFamily.CALCULATION,
                kp_ids=("ALG-QUAD-L4-formula",),
                resolved_at=_T0,
            )
        )

    def mistake_book_query(self, student_id: UUID | None = None) -> dict[str, Any]:
        sid = student_id or STUDENT_A_ID
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        profile = student.to_profile_dict()
        if sid != student.student_id:
            profile = {**profile, "student_id": str(sid)}
        rows = self.service.registry.for_student(sid)
        mistakes = [
            _contract_mistake(m.to_dict())
            for m in sorted(rows, key=lambda x: str(x.mistake_id))
        ]
        return {"student_profile": profile, "mistakes": mistakes}

    def open_mistake(
        self, *, student_id: UUID, mistake_id: UUID
    ) -> dict[str, Any]:
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        if student_id != student.student_id:
            raise ValueError("unknown student for Phase 1")
        mistake = self.service.registry.require(mistake_id)
        if mistake.student_id != student_id:
            raise ValueError("mistake does not belong to student")
        return {
            "mistake": _contract_mistake(mistake.to_dict()),
            "mastery_touched": False,
            "opened": True,
        }

    def capture_mistake_photo(
        self,
        *,
        student_id: UUID,
        image_ref: str,
        subject: str | None = None,
    ) -> dict[str, Any]:
        """TP-23: create Mistake from uploaded image_ref and run OCR (CI Stub)."""
        student = get_settings_runtime().resolve_student(STUDENT_A_ID)
        if student_id != student.student_id:
            raise ValueError("unknown student for Phase 1")
        ref = (image_ref or "").strip()
        if not ref:
            raise ValueError("image_ref required")
        if subject:
            profile_subjects = set(
                student.to_profile_dict().get("enabled_subjects") or []
            )
            if subject not in profile_subjects:
                raise ValueError(f"subject {subject!r} not in enabled_subjects")
        mistake = self.service.create(student=student, image_ref=ref)
        outcome = self.service.run_ocr(
            mistake.mistake_id, student=student, image_ref=ref
        )
        return {
            "mistake": _contract_mistake(outcome.mistake.to_dict()),
            "ocr": {
                "disputed": outcome.disputed,
                "confidence": outcome.confidence,
                "text": outcome.text,
                "ocr_committed": not outcome.disputed,
            },
            "image_ref": ref,
            "mastery_touched": False,
        }


_RUNTIME: MistakeRuntime | None = None


def get_mistake_runtime() -> MistakeRuntime:
    global _RUNTIME
    if _RUNTIME is None:
        _RUNTIME = MistakeRuntime()
    return _RUNTIME


def reset_mistake_runtime() -> MistakeRuntime:
    global _RUNTIME
    _RUNTIME = MistakeRuntime()
    return _RUNTIME
