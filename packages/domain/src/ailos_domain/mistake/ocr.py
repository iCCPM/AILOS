"""Mistake OCR application — Paddle/Stub adapter + low-confidence Dispute (TP-22).

Low confidence does **not** advance Detected → OcrDone (OCR not committed).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ailos_domain.ai.ports import OcrTool
from ailos_domain.ai.validator import OCR_CONFIDENCE_THRESHOLD
from ailos_domain.mistake.errors import MistakeError
from ailos_domain.mistake.models import Mistake, MistakeState
from ailos_domain.mistake.state_machine import assert_transition
from ailos_domain.student import Student


@dataclass(frozen=True, slots=True)
class MistakeOcrOutcome:
    """Result of applying OCR to a Detected mistake."""

    mistake: Mistake
    disputed: bool
    confidence: float
    text: str
    raw: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "mistake": self.mistake.to_dict(),
            "disputed": self.disputed,
            "confidence": self.confidence,
            "text": self.text,
            "ocr_committed": not self.disputed,
        }


def parse_ocr_payload(raw: Mapping[str, Any]) -> tuple[str, float]:
    text = str(raw.get("text") or "").strip()
    conf_raw = raw.get("confidence", 0.0)
    if not isinstance(conf_raw, (int, float)) or isinstance(conf_raw, bool):
        raise MistakeError("OCR confidence must be a number")
    confidence = float(conf_raw)
    if not 0.0 <= confidence <= 1.0:
        raise MistakeError("OCR confidence must be in [0, 1]")
    return text, confidence


def apply_mistake_ocr(
    *,
    mistake: Mistake,
    student: Student,
    ocr: OcrTool,
    image_ref: str | None = None,
    occurred_at: datetime | None = None,
) -> MistakeOcrOutcome:
    """Run OCR tool; commit OcrDone only when confidence ≥ threshold."""
    if mistake.student_id != student.student_id:
        raise MistakeError("mistake does not belong to student")
    if mistake.state is not MistakeState.DETECTED:
        raise MistakeError(
            f"OCR requires Detected, got {mistake.state.value}"
        )
    ref = (image_ref or mistake.image_ref or "").strip()
    if not ref:
        raise MistakeError("image_ref required for Mistake OCR")

    raw = dict(ocr.analyze(ref))
    text, confidence = parse_ocr_payload(raw)
    now = occurred_at or datetime.now(UTC)

    if confidence < OCR_CONFIDENCE_THRESHOLD:
        # Dispute path — provisional text retained for human review; state stays Detected.
        updated = mistake.with_updates(
            updated_at=now,
            ocr_text=text or None,
            set_ocr_text=True,
            dispute_reason="ocr_confidence_below_threshold",
            classify_confidence=confidence,
        )
        return MistakeOcrOutcome(
            mistake=updated,
            disputed=True,
            confidence=confidence,
            text=text,
            raw=raw,
        )

    assert_transition(mistake.state.value, MistakeState.OCR_DONE.value)
    updated = mistake.with_updates(
        state=MistakeState.OCR_DONE,
        updated_at=now,
        ocr_text=text or None,
        set_ocr_text=True,
        classify_confidence=confidence,
        clear_dispute_reason=True,
    )
    return MistakeOcrOutcome(
        mistake=updated,
        disputed=False,
        confidence=confidence,
        text=text,
        raw=raw,
    )


def require_owned_detected(
    registry_get,
    mistake_id: UUID,
    student: Student,
) -> Mistake:
    mistake = registry_get(mistake_id)
    if mistake is None:
        raise MistakeError(f"unknown mistake_id {mistake_id}")
    if mistake.student_id != student.student_id:
        raise MistakeError("mistake does not belong to student")
    return mistake
