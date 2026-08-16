"""PaddleOCR adapter — optional runtime; CI always uses StubOcrTool (TP-22).

Never import ``paddleocr`` at module load. Production may set
``AILOS_OCR=paddle`` when the optional package is installed.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from ailos_domain.ai.ports import StubOcrTool
from ailos_domain.ai.validator import OCR_CONFIDENCE_THRESHOLD


@dataclass
class PaddleOcrTool:
    """Thin adapter around PaddleOCR.analyze → OcrTool contract.

    Raises ``ImportError`` if paddleocr is unavailable — callers must fall back
    to StubOcrTool in CI / local without the optional dependency.
    """

    lang: str = "ch"
    use_angle_cls: bool = True

    def analyze(self, image_ref: str) -> Mapping[str, Any]:
        try:
            from paddleocr import PaddleOCR  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - CI never installs paddle
            raise ImportError(
                "paddleocr is not installed; use StubOcrTool in CI "
                "(set AILOS_OCR=stub or leave unset)"
            ) from exc

        engine = PaddleOCR(use_angle_cls=self.use_angle_cls, lang=self.lang)
        raw = engine.ocr(image_ref, cls=self.use_angle_cls)
        lines: list[str] = []
        confidences: list[float] = []
        for block in raw or ():
            if not block:
                continue
            for row in block:
                if not row or len(row) < 2:
                    continue
                text_part = row[1]
                if isinstance(text_part, (list, tuple)) and len(text_part) >= 2:
                    lines.append(str(text_part[0]))
                    try:
                        confidences.append(float(text_part[1]))
                    except (TypeError, ValueError):
                        pass
                elif isinstance(text_part, str):
                    lines.append(text_part)
        text = "\n".join(lines).strip() or ""
        confidence = (
            sum(confidences) / len(confidences) if confidences else 0.0
        )
        return {
            "text": text,
            "confidence": float(confidence),
            "knowledge_point_ids": [],
            "engine": "paddleocr",
        }


def resolve_ocr_tool(
    *,
    stub: StubOcrTool | None = None,
    force_stub: bool | None = None,
) -> StubOcrTool | PaddleOcrTool:
    """CI / pytest → Stub; runtime may opt into Paddle via ``AILOS_OCR=paddle``."""
    if force_stub is None:
        force_stub = bool(os.environ.get("PYTEST_CURRENT_TEST")) or (
            os.environ.get("AILOS_OCR", "stub").strip().lower()
            in {"", "stub", "fixture", "recorded"}
        )
    if force_stub:
        return stub or StubOcrTool()
    try:
        return PaddleOcrTool()
    except ImportError:
        return stub or StubOcrTool()


__all__ = [
    "OCR_CONFIDENCE_THRESHOLD",
    "PaddleOcrTool",
    "resolve_ocr_tool",
]
