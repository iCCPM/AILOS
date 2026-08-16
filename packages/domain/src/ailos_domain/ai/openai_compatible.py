"""OpenAI-compatible chat completions client (TP-31).

Wire protocol for vendor providers (DeepSeek / Kimi / OpenCode / Qwen / …)
that expose ``/v1/chat/completions``. The settings ``provider`` field stores
the product identity; this module only implements the shared HTTP shape.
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

# Product/vendor ids that speak OpenAI-compatible chat completions.
# ``openai_compatible`` remains a generic alias; prefer real names in settings
# (deepseek / kimi / opencode / …). Unknown non-stub ids also dial the same wire.
KNOWN_CHAT_COMPLETION_PROVIDERS = frozenset(
    {
        "openai_compatible",
        "openai",
        "deepseek",
        "kimi",
        "moonshot",
        "opencode",
        "opencode_go",
        "qwen",
        "dashscope",
        "siliconflow",
        "ollama",
        "lmstudio",
    }
)


def normalize_provider(provider: str) -> str:
    """Lowercase + underscore vendor id (e.g. ``OpenCode Go`` → ``opencode_go``)."""
    return str(provider).strip().lower().replace(" ", "_").replace("-", "_")


def is_stub_provider(provider: str) -> bool:
    return normalize_provider(provider) in {"", "stub"}


def uses_openai_compatible_wire(provider: str) -> bool:
    """Whether ``provider`` dials via OpenAI-compatible ``/v1/chat/completions``.

    ``provider`` is the product identity (deepseek / kimi / opencode / …).
    Wire protocol is shared; ``endpoint`` + ``model_id`` select the service.
    """
    return not is_stub_provider(provider)



def sanitize_secret(text: str, secret: str | None) -> str:
    """Strip raw API key from any user-facing / logged string."""
    if not secret or not text:
        return text
    return text.replace(secret, "[REDACTED]")


def normalize_openai_base(endpoint: str) -> str:
    """Strip trailing API path so base / chat / models URLs share one root.

    Accepts either a root (``https://host`` / ``…/v1``) or a full path such as
    ``…/v1/chat/completions`` or ``…/v1/responses`` (common paste from docs).
    """
    base = endpoint.strip().rstrip("/")
    for suffix in (
        "/chat/completions",
        "/completions",
        "/responses",
        "/messages",
        "/models",
    ):
        if base.endswith(suffix):
            base = base[: -len(suffix)].rstrip("/")
            break
    return base


def chat_completions_url(endpoint: str) -> str:
    """Join base endpoint with ``/v1/chat/completions`` when not already present."""
    base = normalize_openai_base(endpoint)
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return urljoin(base + "/", "v1/chat/completions")


def models_list_url(endpoint: str) -> str:
    """Join base endpoint with ``/v1/models`` when not already present."""
    base = normalize_openai_base(endpoint)
    if base.endswith("/v1"):
        return f"{base}/models"
    return urljoin(base + "/", "v1/models")


def prompt_to_messages(
    prompt: Mapping[str, Any],
    *,
    role: str,
    capability: str | None,
) -> list[dict[str, str]]:
    """Map domain prompt → OpenAI chat messages; ask for JSON object reply.

    Optional ``prompt["history"]`` is a list of ``{role, content}`` turns
    (user/assistant) prepended before the current user message (Companion memory).
    """
    if capability:
        cap_note = f" capability={capability}"
        shape = (
            "Reply with a single JSON object only — no markdown fences. "
            "Include the fields required for this capability."
        )
    else:
        cap_note = " (dialogue)"
        shape = (
            "Reply with a single JSON object only — no markdown fences. "
            'Required shape: {"message": "<your reply in the student\'s language>"}. '
            "Do not wrap the reply in replies[] or other nested arrays. "
            "Use prior turns in this chat for continuity when present."
        )
    system = f"You are the AILOS {role} persona{cap_note}. {shape}"
    if "text" in prompt and prompt["text"] is not None:
        user = str(prompt["text"])
    elif "message" in prompt and prompt["message"] is not None:
        user = str(prompt["message"])
    else:
        # Avoid dumping history twice into the user blob.
        slim = {k: v for k, v in dict(prompt).items() if k != "history"}
        user = json.dumps(slim, ensure_ascii=False)

    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    history = prompt.get("history")
    if isinstance(history, list):
        for turn in history:
            if not isinstance(turn, Mapping):
                continue
            turn_role = str(turn.get("role") or "").strip().lower()
            content = turn.get("content")
            if turn_role not in {"user", "assistant"}:
                continue
            if not isinstance(content, str) or not content.strip():
                continue
            messages.append({"role": turn_role, "content": content.strip()})
    messages.append({"role": "user", "content": user})
    return messages


def parse_chat_content(content: str) -> Mapping[str, Any] | str:
    """Parse assistant content into Mapping when JSON object; else raw string.

    Fence-stripped plain text is returned as-is; dialogue path coerces to message.
    """
    text = content.strip()
    if text.startswith("```"):
        # Drop optional ```json fence.
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    if not text:
        return ""
    try:
        loaded = json.loads(text)
    except json.JSONDecodeError:
        return text
    if isinstance(loaded, dict):
        return loaded
    return text


def coerce_dialogue_output(raw: Mapping[str, Any] | str) -> dict[str, Any]:
    """Normalize live dialogue output to a dict with a visible message field."""
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return {"message": "（这一下没生成文字，请再发一句。）"}
        # Double-encoded JSON object: "{\"message\":\"...\"}" → unwrap once.
        if text[0] in "{[":
            try:
                loaded = json.loads(text)
            except json.JSONDecodeError:
                return {"message": text}
            if isinstance(loaded, Mapping):
                return coerce_dialogue_output(dict(loaded))
            if isinstance(loaded, str) and loaded.strip():
                return coerce_dialogue_output(loaded.strip())
            return {"message": text}
        return {"message": text}
    if isinstance(raw, Mapping):
        data = dict(raw)
        for key in ("message", "explanation", "text", "content", "reply"):
            val = data.get(key)
            if isinstance(val, str) and val.strip():
                inner = val.strip()
                # Nested JSON-as-string in message field.
                if inner[0] in "{[":
                    try:
                        nested = json.loads(inner)
                    except json.JSONDecodeError:
                        return data
                    if isinstance(nested, Mapping):
                        return coerce_dialogue_output(dict(nested))
                    if isinstance(nested, str) and nested.strip():
                        data[key] = nested.strip()
                        return data
                return data
        replies = data.get("replies")
        if isinstance(replies, list) and replies:
            first = replies[0]
            if isinstance(first, Mapping):
                for key in ("message", "text", "content"):
                    val = first.get(key)
                    if isinstance(val, str) and val.strip():
                        return data
            elif isinstance(first, str) and first.strip():
                return {"message": first.strip()}
        if data:
            return data
        return {
            "message": "（这一下没生成文字，请再发一句。）",
        }
    return {"message": "（这一下没生成文字，请再发一句。）"}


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
        out = self._extract_content(raw, api_key=api_key)
        if capability is None:
            return coerce_dialogue_output(out)
        return out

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

    def _get_json_with_status(
        self, url: str, *, api_key: str | None
    ) -> tuple[Mapping[str, Any], int]:
        headers = {"Accept": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        try:
            response = self._http().get(url, headers=headers)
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
        return self._parse_json_response(response, api_key=api_key)

    def list_models(
        self, *, endpoint: str, api_key: str | None = None
    ) -> dict[str, Any]:
        """GET ``/v1/models`` — returns sorted model ids (Settings dropdown).

        Some providers (e.g. OpenCode Go) expose the catalog without auth;
        pass ``api_key`` when the vendor requires it.
        """
        url = models_list_url(endpoint)
        started = time.perf_counter()
        raw, status = self._get_json_with_status(url, api_key=api_key)
        latency_ms = int((time.perf_counter() - started) * 1000)
        data = raw.get("data")
        if not isinstance(data, list):
            raise ProviderError(
                "provider models response missing data[]",
                category="format",
                http_status=status,
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        ids: list[str] = []
        for item in data:
            if isinstance(item, Mapping) and isinstance(item.get("id"), str):
                mid = str(item["id"]).strip()
                if mid:
                    ids.append(mid)
            elif isinstance(item, str) and item.strip():
                ids.append(item.strip())
        unique = sorted(set(ids))
        return {
            "ok": True,
            "model_ids": unique,
            "http_status": status,
            "latency_ms": latency_ms,
            "detail": f"listed {len(unique)} models",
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
        return self._parse_json_response(response, api_key=api_key)

    def _parse_json_response(
        self, response: httpx.Response, *, api_key: str
    ) -> tuple[Mapping[str, Any], int]:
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
        # Some providers return content as a list of parts or null when empty.
        if isinstance(content, list):
            parts: list[str] = []
            for part in content:
                if isinstance(part, str):
                    parts.append(part)
                elif isinstance(part, Mapping):
                    text_part = part.get("text")
                    if isinstance(text_part, str):
                        parts.append(text_part)
            content = "".join(parts)
        if content is None:
            content = ""
        if not isinstance(content, str):
            raise ProviderError(
                "provider content must be a string",
                category="format",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        # Defensive: never echo key if provider mirrored it.
        content = sanitize_secret(content, api_key)
        return parse_chat_content(content)
