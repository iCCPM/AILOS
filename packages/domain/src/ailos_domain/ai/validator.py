"""Output Validator — JSON shape + knowledge-point existence (AI_ARCHITECTURE §3).

No third-party jsonschema dependency (unapproved). Structural checks are explicit.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ailos_domain.ai.audit import VALIDATOR_VERSION
from ailos_domain.ai.errors import OutputValidationError
from ailos_domain.ai.registry import AICapability
from ailos_domain.knowledge.graph import KnowledgeGraph

# Keys that claim formal TOC/CCPM gaps — Diagnosing must not invent these.
_FORMAL_GAP_KEYS = frozenset(
    {
        "formal_gaps",
        "formal_gap",
        "drum",
        "is_drum",
        "gap_ids",
        "constraint_gaps",
    }
)

OCR_CONFIDENCE_THRESHOLD = 0.6


@dataclass(frozen=True, slots=True)
class ValidationResult:
    ok: bool
    parsed: Mapping[str, Any] | None
    reason: str | None = None
    dispute: bool = False

    @property
    def validator_version(self) -> str:
        return VALIDATOR_VERSION


def parse_model_output(raw: Mapping[str, Any] | str) -> dict[str, Any]:
    """Parse model output to a dict. Bad JSON → OutputValidationError."""
    if isinstance(raw, Mapping):
        return dict(raw)
    if not isinstance(raw, str):
        raise OutputValidationError(f"output must be mapping or JSON string, got {type(raw)}")
    text = raw.strip()
    if not text:
        raise OutputValidationError("empty model output")
    try:
        loaded = json.loads(text)
    except json.JSONDecodeError as exc:
        raise OutputValidationError(f"bad JSON rejected: {exc}") from exc
    if not isinstance(loaded, dict):
        raise OutputValidationError("AI output JSON must be an object")
    return loaded


def _require_str(obj: Mapping[str, Any], key: str) -> str:
    val = obj.get(key)
    if not isinstance(val, str) or not val.strip():
        raise OutputValidationError(f"missing/invalid string field {key!r}")
    return val


def _optional_kp_ids(obj: Mapping[str, Any]) -> list[str]:
    raw = obj.get("knowledge_point_ids", [])
    if raw is None:
        return []
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        raise OutputValidationError("knowledge_point_ids must be a list of strings")
    out: list[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            raise OutputValidationError("knowledge_point_ids entries must be non-empty strings")
        out.append(item)
    return out


def assert_knowledge_points_exist(graph: KnowledgeGraph, kp_ids: Sequence[str]) -> None:
    """AC: fictional knowledge-point IDs are rejected."""
    missing = [kid for kid in kp_ids if graph.get_node(kid) is None]
    if missing:
        raise OutputValidationError(
            f"fictional knowledge point id(s) rejected: {missing}"
        )


def _validate_diagnosing(obj: Mapping[str, Any]) -> None:
    _require_str(obj, "explanation")
    _optional_kp_ids(obj)
    # May include hypotheses; must not invent formal gaps.
    for key in _FORMAL_GAP_KEYS:
        if key in obj and obj[key] not in (None, [], {}, False):
            raise OutputValidationError(
                f"Diagnosing must not invent formal gap via {key!r}; "
                "Gap/Drum are computed by Constraint Engine (TP-16)"
            )


def _validate_reviewing(obj: Mapping[str, Any]) -> None:
    verdict = _require_str(obj, "verdict")
    if verdict not in {"pass", "reject", "dispute"}:
        raise OutputValidationError("Reviewing.verdict must be pass|reject|dispute")
    _require_str(obj, "target_ref")


def _validate_generating(obj: Mapping[str, Any]) -> None:
    _require_str(obj, "draft_type")
    _require_str(obj, "content_body")
    kps = _optional_kp_ids(obj)
    if not kps:
        raise OutputValidationError("Generating requires knowledge_point_ids")


def _validate_curating(obj: Mapping[str, Any]) -> None:
    action = _require_str(obj, "action")
    if action not in {"tag_revise", "delist"}:
        raise OutputValidationError("Curating.action must be tag_revise|delist")
    _require_str(obj, "content_item_id")


def _validate_collecting(obj: Mapping[str, Any]) -> None:
    """Collecting primary path is browser-use; orchestrator only needs an object."""
    if not isinstance(obj, Mapping):
        raise OutputValidationError("Collecting output must be an object")


def _validate_ocr(obj: Mapping[str, Any]) -> bool:
    """Returns True when low-confidence → Dispute path."""
    _require_str(obj, "text")
    conf = obj.get("confidence")
    if not isinstance(conf, (int, float)) or isinstance(conf, bool):
        raise OutputValidationError("OCR Analysis.confidence must be a number")
    if not 0.0 <= float(conf) <= 1.0:
        raise OutputValidationError("OCR Analysis.confidence must be in [0, 1]")
    _optional_kp_ids(obj)
    return float(conf) < OCR_CONFIDENCE_THRESHOLD


def _validate_dialogue(obj: Mapping[str, Any]) -> None:
    """Dialogue-only (no capability): require a user-visible message field."""
    if any(
        isinstance(obj.get(k), str) and str(obj.get(k)).strip()
        for k in ("message", "explanation", "text")
    ):
        return
    # Common live-model nest: {"replies":[{"text":"..."}]}
    replies = obj.get("replies")
    if isinstance(replies, list) and replies:
        first = replies[0]
        if isinstance(first, Mapping):
            for k in ("text", "message", "content"):
                val = first.get(k)
                if isinstance(val, str) and val.strip():
                    return
    raise OutputValidationError("dialogue output requires message or explanation")


_CAPABILITY_VALIDATORS = {
    AICapability.DIAGNOSING: _validate_diagnosing,
    AICapability.REVIEWING: _validate_reviewing,
    AICapability.GENERATING: _validate_generating,
    AICapability.CURATING: _validate_curating,
    AICapability.COLLECTING: _validate_collecting,
}


@dataclass
class OutputValidator:
    """JSON schema + KP existence checks. Version pinned for audit."""

    graph: KnowledgeGraph
    version: str = VALIDATOR_VERSION

    def validate(
        self,
        raw: Mapping[str, Any] | str,
        *,
        capability: AICapability | None,
    ) -> ValidationResult:
        try:
            parsed = parse_model_output(raw)
        except OutputValidationError as exc:
            # Dialogue: live models often return plain text / empty instead of JSON.
            if capability is None:
                plain = _dialogue_plain_text_fallback(raw)
                if plain is not None:
                    parsed = {"message": plain}
                else:
                    # Empty content still surfaces a soft reply instead of bad JSON.
                    parsed = {"message": "（这一下没生成文字，请再发一句。）"}
            else:
                return ValidationResult(ok=False, parsed=None, reason=str(exc))

        try:
            dispute = False
            if capability is None:
                _validate_dialogue(parsed)
            elif capability is AICapability.OCR_ANALYSIS:
                dispute = _validate_ocr(parsed)
            else:
                _CAPABILITY_VALIDATORS[capability](parsed)

            kp_ids = _optional_kp_ids(parsed)
            assert_knowledge_points_exist(self.graph, kp_ids)
        except OutputValidationError as exc:
            return ValidationResult(ok=False, parsed=parsed, reason=str(exc))

        return ValidationResult(ok=True, parsed=parsed, reason=None, dispute=dispute)


def _dialogue_plain_text_fallback(raw: Mapping[str, Any] | str) -> str | None:
    """Return plain assistant text when dialogue output is not JSON."""
    if isinstance(raw, str):
        text = raw.strip()
        return text or None
    return None
