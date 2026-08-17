"""PaddleOCR adapter — optional runtime; CI always uses StubOcrTool (TP-22).

Never import ``paddleocr`` at module load. Production may set
``AILOS_OCR=paddle`` when the optional package is installed.

Pinned combo (Python 3.13 + Windows CPU, owner-verified 2026-08-17):
``paddlepaddle==3.2.2`` + ``paddleocr==3.7.0`` + ``paddlex==3.7.2``.
Paddle 3.3.x hits create_predictor JSON parse / oneDNN PIR bugs; do not
upgrade without re-verification.

Windows note: paddle C++ inference cannot open model files under a
non-ASCII home (e.g. Chinese username). Set ``PADDLE_PDX_CACHE_HOME`` to an
ASCII path, or let this adapter auto-fallback before the first import.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ailos_domain.ai.ports import StubOcrTool
from ailos_domain.ai.validator import OCR_CONFIDENCE_THRESHOLD


def _is_ascii_path(path: str) -> bool:
    try:
        path.encode("ascii")
    except UnicodeEncodeError:
        return False
    return True


def ensure_paddlex_ascii_cache() -> str | None:
    """Ensure paddlex model cache is on an ASCII path (Windows C++ loader).

    Returns the cache dir when it had to be set/overridden; otherwise None.
    Must run **before** importing paddleocr/paddlex (CACHE_DIR is read once).
    """
    existing = (os.environ.get("PADDLE_PDX_CACHE_HOME") or "").strip()
    if existing and _is_ascii_path(existing):
        return None
    if existing and not _is_ascii_path(existing):
        # Explicit but unusable — fall through to ASCII default.
        pass
    else:
        home = str(Path.home())
        if _is_ascii_path(home):
            return None

    for candidate in (
        (os.environ.get("AILOS_PADDLEX_CACHE") or "").strip(),
        str(Path.cwd() / ".paddlex_cache"),
        r"C:\ailos_paddlex_cache",
    ):
        if candidate and _is_ascii_path(candidate):
            os.environ["PADDLE_PDX_CACHE_HOME"] = candidate
            Path(candidate).mkdir(parents=True, exist_ok=True)
            return candidate
    return None


def _extract_rec_from_mapping(data: Mapping[str, Any]) -> tuple[list[str], list[float]]:
    payload: Mapping[str, Any] = data
    if "res" in data and isinstance(data["res"], Mapping):
        payload = data["res"]  # type: ignore[assignment]
    texts = payload.get("rec_texts")
    scores = payload.get("rec_scores")
    if texts is None and isinstance(payload.get("overall_ocr_res"), Mapping):
        nested = payload["overall_ocr_res"]  # type: ignore[index]
        texts = nested.get("rec_texts")
        scores = nested.get("rec_scores")
    lines = [str(t) for t in (texts or ()) if t is not None]
    confidences: list[float] = []
    for s in scores or ():
        try:
            confidences.append(float(s))
        except (TypeError, ValueError):
            pass
    return lines, confidences


def _parse_predict_items(raw: Any) -> tuple[list[str], list[float]]:
    """Parse paddleocr 3.x ``predict`` / deprecated ``ocr`` result shapes."""
    lines: list[str] = []
    confidences: list[float] = []

    if raw is None:
        return lines, confidences

    items: list[Any]
    if isinstance(raw, Mapping):
        items = [raw]
    elif isinstance(raw, (list, tuple)):
        items = list(raw)
    else:
        items = [raw]

    for item in items:
        if item is None:
            continue
        # Result object with .rec_texts / .json (paddleocr 3.x)
        if hasattr(item, "rec_texts"):
            texts = getattr(item, "rec_texts", None) or ()
            scores = getattr(item, "rec_scores", None) or ()
            lines.extend(str(t) for t in texts if t is not None)
            for s in scores:
                try:
                    confidences.append(float(s))
                except (TypeError, ValueError):
                    pass
            continue
        if hasattr(item, "json"):
            data = item.json
            if isinstance(data, Mapping):
                t, c = _extract_rec_from_mapping(data)
                lines.extend(t)
                confidences.extend(c)
                continue
        if isinstance(item, Mapping):
            # paddleocr 3.x dict page OR legacy nested [[box, (text, score)], ...]
            if "rec_texts" in item or "res" in item or "overall_ocr_res" in item:
                t, c = _extract_rec_from_mapping(item)
                lines.extend(t)
                confidences.extend(c)
                continue
            # Unexpected mapping — skip
            continue
        if isinstance(item, (list, tuple)):
            # Legacy paddleocr 2.x: list of [box, (text, conf)] rows
            for row in item:
                if not row or not isinstance(row, (list, tuple)) or len(row) < 2:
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

    return lines, confidences


@dataclass
class PaddleOcrTool:
    """Thin adapter around PaddleOCR.predict → OcrTool contract.

    Raises ``ImportError`` if paddleocr is unavailable — callers must fall back
    to StubOcrTool in CI / local without the optional dependency.
    """

    lang: str = "ch"
    # Legacy paddleocr 2.x name retained for callers; 3.x uses textline flag below.
    use_angle_cls: bool = False
    # Minimal pipeline — owner-verified on Win+py3.13 (avoids doc-ori path issues).
    use_doc_orientation_classify: bool = False
    use_doc_unwarping: bool = False
    use_textline_orientation: bool = False
    # Paddle 3.3.x oneDNN/PIR workaround; harmless on 3.2.2.
    enable_mkldnn: bool = False
    _engine: Any = field(default=None, init=False, repr=False, compare=False)

    def _get_engine(self) -> Any:
        if self._engine is not None:
            return self._engine
        ensure_paddlex_ascii_cache()
        # Skip hoster connectivity probe on first run (offline / slow networks).
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        try:
            from paddleocr import PaddleOCR  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - CI never installs paddle
            raise ImportError(
                "paddleocr is not installed; use StubOcrTool in CI "
                "(set AILOS_OCR=stub or leave unset)"
            ) from exc

        textline = self.use_textline_orientation or self.use_angle_cls
        self._engine = PaddleOCR(
            lang=self.lang,
            use_doc_orientation_classify=self.use_doc_orientation_classify,
            use_doc_unwarping=self.use_doc_unwarping,
            use_textline_orientation=textline,
            enable_mkldnn=self.enable_mkldnn,
        )
        return self._engine

    def analyze(self, image_ref: str) -> Mapping[str, Any]:
        engine = self._get_engine()
        # paddleocr 3.x: predict; 2.x callers may still hit .ocr via predict path.
        if hasattr(engine, "predict"):
            raw = engine.predict(image_ref)
        else:  # pragma: no cover - legacy paddleocr 2.x
            raw = engine.ocr(image_ref, cls=self.use_angle_cls)
        lines, confidences = _parse_predict_items(raw)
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
        import paddleocr  # noqa: F401  # type: ignore[import-not-found]
    except ImportError:
        return stub or StubOcrTool()
    return PaddleOcrTool()


__all__ = [
    "OCR_CONFIDENCE_THRESHOLD",
    "PaddleOcrTool",
    "ensure_paddlex_ascii_cache",
    "resolve_ocr_tool",
]
