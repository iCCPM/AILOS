"""OpenAI-compatible chat completions client (TP-31).

Works with DeepSeek / Moonshot / Qwen and any ``/v1/chat/completions`` endpoint.
Uses httpx only (no vendor SDK). API keys enter Authorization only — never logs,
audit hashes, or exception detail strings.
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin

import httpx

from ailos_domain.ai.errors import ProviderError

PROVIDER_OPENAI_COMPATIBLE = "openai_compatible"


def sanitize_secret(text: str, secret: str | None) -> str:
    """Strip raw API key from any user-facing / logged string."""
    if not secret or not text:
        return text
    return text.replace(secret, "[REDACTED]")


def chat_completions_url(endpoint: str) -> str:
    """Join base endpoint with ``/v1/chat/completions`` when not already present."""
    base = endpoint.strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return urljoin(base + "/", "v1/chat/completions")


def prompt_to_messages(
    prompt: Mapping[str, Any],
    *,
    role: str,
    capability: str | None,
) -> list[dict[str, str]]:
    """Map domain prompt → OpenAI chat messages; ask for JSON object reply."""
    cap_note = f" capability={capability}" if capability else " (dialogue)"
    system = (
        f"You are the AILOS {role} persona{cap_note}. "
        "Reply with a single JSON object only — no markdown fences."
    )
    if "text" in prompt and prompt["text"] is not None:
        user = str(prompt["text"])
    elif "message" in prompt and prompt["message"] is not None:
        user = str(prompt["message"])
    else:
        user = json.dumps(dict(prompt), ensure_ascii=False)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def parse_chat_content(content: str) -> Mapping[str, Any] | str:
    """Parse assistant content into Mapping when JSON object; else raw string."""
    text = content.strip()
    if text.startswith("```"):
        # Drop optional ```json fence.
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        loaded = json.loads(text)
    except json.JSONDecodeError:
        return content
    if isinstance(loaded, dict):
        return loaded
    return content


@dataclass
class OpenAICompatibleClient:
    """Minimal chat-completions adapter; inject ``transport`` for CI MockTransport."""

    timeout: float = 30.0
    transport: httpx.BaseTransport | None = None
    _client: httpx.Client | None = field(default=None, repr=False)

    def _http(self) -> httpx.Client:
        if self._client is None:
            kwargs: dict[str, Any] = {"timeout": self.timeout}
            if self.transport is not None:
                kwargs["transport"] = self.transport
            self._client = httpx.Client(**kwargs)
        return self._client

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def complete(
        self,
        *,
        endpoint: str,
        model_id: str,
        api_key: str,
        prompt: Mapping[str, Any],
        role: str,
        capability: str | None,
        max_tokens: int | None = None,
    ) -> Mapping[str, Any] | str:
        url = chat_completions_url(endpoint)
        body: dict[str, Any] = {
            "model": model_id,
            "messages": prompt_to_messages(prompt, role=role, capability=capability),
        }
        if max_tokens is not None:
            body["max_tokens"] = max_tokens
        raw = self._post_json(url, api_key=api_key, body=body)
        return self._extract_content(raw, api_key=api_key)

    def probe(
        self,
        *,
        endpoint: str,
        model_id: str,
        api_key: str,
    ) -> dict[str, Any]:
        """Minimal live dial (max_tokens=1) for Settings connection test."""
        url = chat_completions_url(endpoint)
        body = {
            "model": model_id,
            "messages": [{"role": "user", "content": "ping"}],
            "max_tokens": 1,
        }
        started = time.perf_counter()
        raw, status = self._post_json_with_status(url, api_key=api_key, body=body)
        latency_ms = int((time.perf_counter() - started) * 1000)
        # Ensure shape is parseable enough to prove the pipe works.
        _ = self._extract_content(raw, api_key=api_key)
        return {
            "ok": True,
            "http_status": status,
            "latency_ms": latency_ms,
            "detail": "connection_test_live_ok",
        }

    def _post_json(
        self, url: str, *, api_key: str, body: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        data, _status = self._post_json_with_status(url, api_key=api_key, body=body)
        return data

    def _post_json_with_status(
        self, url: str, *, api_key: str, body: Mapping[str, Any]
    ) -> tuple[Mapping[str, Any], int]:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        try:
            response = self._http().post(url, headers=headers, json=dict(body))
        except httpx.TimeoutException as exc:
            raise ProviderError(
                "provider network timeout",
                category="network",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            ) from exc
        except httpx.TransportError as exc:
            raise ProviderError(
                sanitize_secret(f"provider network error: {exc}", api_key),
                category="network",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            ) from exc

        status = response.status_code
        text = sanitize_secret(response.text, api_key)
        if status in {401, 403}:
            raise ProviderError(
                f"provider auth failed (HTTP {status})",
                category="auth",
                http_status=status,
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        if status == 429:
            raise ProviderError(
                "provider rate limited (HTTP 429)",
                category="rate_limit",
                http_status=status,
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        if status >= 400:
            raise ProviderError(
                f"provider HTTP {status}: {text[:200]}",
                category="network" if status >= 500 else "format",
                http_status=status,
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        try:
            data = response.json()
        except json.JSONDecodeError as exc:
            raise ProviderError(
                "provider response is not JSON",
                category="format",
                http_status=status,
                provider=PROVIDER_OPENAI_COMPATIBLE,
            ) from exc
        if not isinstance(data, dict):
            raise ProviderError(
                "provider JSON root must be an object",
                category="format",
                http_status=status,
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        return data, status

    def _extract_content(
        self, raw: Mapping[str, Any], *, api_key: str
    ) -> Mapping[str, Any] | str:
        choices = raw.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderError(
                "provider response missing choices",
                category="format",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        first = choices[0]
        if not isinstance(first, Mapping):
            raise ProviderError(
                "provider choice entry invalid",
                category="format",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        message = first.get("message")
        if not isinstance(message, Mapping):
            raise ProviderError(
                "provider message missing",
                category="format",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        content = message.get("content")
        if not isinstance(content, str):
            raise ProviderError(
                "provider content must be a string",
                category="format",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        # Defensive: never echo key if provider mirrored it.
        content = sanitize_secret(content, api_key)
        return parse_chat_content(content)
