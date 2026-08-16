"""Pluggable AI tool ports — Model Router / Policy / OCR / STT (AI_ARCHITECTURE §3).

TP-18 ships deterministic stubs only; no real LLM / OCR / STT in CI.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol


class ModelRouter(Protocol):
    """Selects a model and returns structured output for a prompt."""

    @property
    def model_id(self) -> str: ...

    def complete(
        self,
        *,
        role: str,
        capability: str | None,
        prompt: Mapping[str, Any],
    ) -> Mapping[str, Any] | str: ...


class PolicyEngine(Protocol):
    """Role / safety / PII policy gate before model call."""

    def check(
        self,
        *,
        role: str,
        capability: str | None,
        prompt: Mapping[str, Any],
    ) -> None: ...


class OcrTool(Protocol):
    def analyze(self, image_ref: str) -> Mapping[str, Any]: ...


class SttTool(Protocol):
    def transcribe(self, audio_ref: str) -> Mapping[str, Any]: ...


@dataclass
class StubPolicy:
    """Always-allow deterministic policy stub."""

    def check(
        self,
        *,
        role: str,
        capability: str | None,
        prompt: Mapping[str, Any],
    ) -> None:
        del role, capability, prompt


@dataclass
class StubModelRouter:
    """Deterministic model stub — returns canned structured JSON; never calls network."""

    model_id: str = "stub-model:v1"
    canned: Mapping[str, Any] | str | None = None
    raw_bad_json: str | None = None

    def complete(
        self,
        *,
        role: str,
        capability: str | None,
        prompt: Mapping[str, Any],
    ) -> Mapping[str, Any] | str:
        del role, capability, prompt
        if self.raw_bad_json is not None:
            return self.raw_bad_json
        if self.canned is not None:
            return self.canned
        return {
            "explanation": "stub explanation",
            "knowledge_point_ids": [],
            "hypotheses": [],
        }


@dataclass
class CapabilityAwareStubRouter:
    """Stub that picks canned output by capability (or ``dialogue`` when capability is None)."""

    model_id: str = "stub-model:v1"
    responses: Mapping[str, Mapping[str, Any] | str] = field(default_factory=dict)
    fallback: Mapping[str, Any] | str | None = None

    def complete(
        self,
        *,
        role: str,
        capability: str | None,
        prompt: Mapping[str, Any],
    ) -> Mapping[str, Any] | str:
        del role, prompt
        key = capability if capability else "dialogue"
        if key in self.responses:
            return self.responses[key]
        if self.fallback is not None:
            return self.fallback
        return {"message": "stub dialogue", "knowledge_point_ids": []}


@dataclass
class StubOcrTool:
    """Deterministic OCR stub — confidence controllable for Dispute tests."""

    text: str = "stub ocr text"
    confidence: float = 0.9
    knowledge_point_ids: tuple[str, ...] = ()

    def analyze(self, image_ref: str) -> Mapping[str, Any]:
        del image_ref
        return {
            "text": self.text,
            "confidence": self.confidence,
            "knowledge_point_ids": list(self.knowledge_point_ids),
        }


@dataclass
class StubSttTool:
    transcript: str = "stub transcript"
    confidence: float = 0.95

    def transcribe(self, audio_ref: str) -> Mapping[str, Any]:
        del audio_ref
        return {"transcript": self.transcript, "confidence": self.confidence}
