"""TP-31 — OpenAI-compatible provider, live dial, CI zero-network."""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import httpx
import pytest

from ailos_domain.ai import (
    AIRole,
    CapabilityAwareStubRouter,
    ConfigurableModelRouter,
    ModelRouteStore,
    OpenAICompatibleClient,
    PROVIDER_OPENAI_COMPATIBLE,
    ProviderError,
    sanitize_secret,
)
from ailos_domain.ai.model_routes import assert_no_secret_in_text
from ailos_domain.ai.openai_compatible import chat_completions_url

SECRET = f"sk-live-NEVER-LEAK-{uuid4().hex}"
MOCK_HOST = "https://llm.mock.test"


def _chat_ok_payload(content: dict[str, Any] | str) -> dict[str, Any]:
    body = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    return {
        "id": "chatcmpl-mock",
        "choices": [{"message": {"role": "assistant", "content": body}}],
    }


def _mock_transport(
    *,
    status: int = 200,
    payload: dict[str, Any] | None = None,
    text: str | None = None,
    calls: list[httpx.Request] | None = None,
) -> httpx.MockTransport:
    recorded = calls if calls is not None else []

    def handler(request: httpx.Request) -> httpx.Response:
        recorded.append(request)
        # CI zero-network: only mock host allowed.
        assert request.url.host == "llm.mock.test", f"unexpected host {request.url.host}"
        auth = request.headers.get("Authorization", "")
        assert SECRET in auth
        # Key must not appear in JSON body (only Authorization header).
        body_text = request.content.decode("utf-8", errors="replace")
        assert SECRET not in body_text
        if text is not None:
            return httpx.Response(status, text=text)
        return httpx.Response(status, json=payload or _chat_ok_payload({"message": "ok"}))

    return httpx.MockTransport(handler)


def test_chat_completions_url_join() -> None:
    assert chat_completions_url("https://api.example.com") == (
        "https://api.example.com/v1/chat/completions"
    )
    assert chat_completions_url("https://api.example.com/v1") == (
        "https://api.example.com/v1/chat/completions"
    )
    assert chat_completions_url("https://api.example.com/v1/chat/completions") == (
        "https://api.example.com/v1/chat/completions"
    )


def test_connection_live_auth_failure_is_not_fake_ok() -> None:
    """AC: dial failure returns explicit error — not hardcoded ok."""
    calls: list[httpx.Request] = []
    client = OpenAICompatibleClient(
        transport=_mock_transport(status=401, payload={"error": "bad key"}, calls=calls)
    )
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider=PROVIDER_OPENAI_COMPATIBLE,
        model_id="deepseek-chat",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    router = ConfigurableModelRouter(store=store, force_stub=False, live=client)
    result = router.test_connection(role=AIRole.COMPANION.value, capability=None)
    assert result["ok"] is False
    assert result["mode"] == "live"
    assert result["error_category"] == "auth"
    assert result["http_status"] == 401
    assert "connection_test_stub_ok" not in str(result)
    assert SECRET not in json.dumps(result)
    assert calls, "expected mock dial"


def test_complete_live_isomorphic_with_stub_dialogue_contract() -> None:
    """AC: live complete output structure matches stub Mapping contract."""
    stub = CapabilityAwareStubRouter(
        responses={
            "dialogue": {
                "message": "stub dialogue",
                "knowledge_point_ids": ["ALG-QUAD-L4-formula"],
            }
        }
    )
    live_body = {
        "message": "live dialogue from mock",
        "knowledge_point_ids": ["ALG-QUAD-L4-formula"],
    }
    client = OpenAICompatibleClient(
        transport=_mock_transport(payload=_chat_ok_payload(live_body))
    )
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider=PROVIDER_OPENAI_COMPATIBLE,
        model_id="mock-model",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    live_router = ConfigurableModelRouter(
        store=store, force_stub=False, live=client, stub=stub
    )
    stub_out = stub.complete(
        role=AIRole.COMPANION.value, capability=None, prompt={"message": "hi"}
    )
    live_out = live_router.complete(
        role=AIRole.COMPANION.value, capability=None, prompt={"message": "hi"}
    )
    assert isinstance(stub_out, dict)
    assert isinstance(live_out, dict)
    assert set(stub_out.keys()) == set(live_out.keys())
    assert isinstance(live_out["message"], str)
    assert isinstance(live_out["knowledge_point_ids"], list)
    assert live_router.model_id == "mock-model"


def test_complete_does_not_silently_fallback_to_stub_on_failure() -> None:
    client = OpenAICompatibleClient(
        transport=_mock_transport(status=500, payload={"error": "boom"})
    )
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.TEACHER.value,
        capability=None,
        provider=PROVIDER_OPENAI_COMPATIBLE,
        model_id="x",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    router = ConfigurableModelRouter(store=store, force_stub=False, live=client)
    with pytest.raises(ProviderError) as ei:
        router.complete(
            role=AIRole.TEACHER.value, capability=None, prompt={"text": "explain"}
        )
    assert ei.value.category in {"network", "format"}
    assert SECRET not in str(ei.value)
    assert SECRET not in ei.value.detail


def test_force_stub_never_dials_even_when_provider_is_live() -> None:
    """AC: CI / force_stub → zero network."""
    dialed = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal dialed
        dialed = True
        return httpx.Response(200, json=_chat_ok_payload({"message": "should-not-run"}))

    client = OpenAICompatibleClient(transport=httpx.MockTransport(handler))
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider=PROVIDER_OPENAI_COMPATIBLE,
        model_id="should-not-call",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    router = ConfigurableModelRouter(store=store, force_stub=True, live=client)
    out = router.complete(
        role=AIRole.COMPANION.value, capability=None, prompt={"message": "hi"}
    )
    assert isinstance(out, dict)
    assert dialed is False
    probe = router.test_connection(role=AIRole.COMPANION.value, capability=None)
    assert probe["mode"] == "stub"
    assert probe["ok"] is True
    assert dialed is False


def test_ci_zero_network_mock_host_only() -> None:
    """AC: live tests only hit MockTransport host — never public internet."""
    calls: list[httpx.Request] = []
    client = OpenAICompatibleClient(
        transport=_mock_transport(
            payload=_chat_ok_payload({"message": "ok", "knowledge_point_ids": []}),
            calls=calls,
        )
    )
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider=PROVIDER_OPENAI_COMPATIBLE,
        model_id="m",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    router = ConfigurableModelRouter(store=store, force_stub=False, live=client)
    router.complete(role=AIRole.COMPANION.value, capability=None, prompt={"message": "x"})
    assert len(calls) == 1
    assert calls[0].url.host == "llm.mock.test"
    assert calls[0].url.scheme == "https"


def test_key_never_leaks_in_errors_logs_or_audit_hashes() -> None:
    """AC: key leak static scan — errors / sanitized text / hashes clean."""
    client = OpenAICompatibleClient(
        transport=_mock_transport(status=401, payload={"error": f"bad {SECRET}"})
    )
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider=PROVIDER_OPENAI_COMPATIBLE,
        model_id="m",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    router = ConfigurableModelRouter(store=store, force_stub=False, live=client)
    result = router.test_connection(role=AIRole.COMPANION.value, capability=None)
    blob = json.dumps(result, ensure_ascii=False)
    assert SECRET not in blob
    assert_no_secret_in_text(blob, store.keys._secrets)

    with pytest.raises(ProviderError) as ei:
        router.complete(
            role=AIRole.COMPANION.value, capability=None, prompt={"message": "hello"}
        )
    assert SECRET not in str(ei.value)
    assert SECRET not in ei.value.detail
    assert sanitize_secret(f"leak {SECRET}", SECRET) == "leak [REDACTED]"


def test_rate_limit_and_format_categories() -> None:
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider=PROVIDER_OPENAI_COMPATIBLE,
        model_id="m",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    rl = OpenAICompatibleClient(
        transport=_mock_transport(status=429, payload={"error": "slow down"})
    )
    with pytest.raises(ProviderError) as e429:
        ConfigurableModelRouter(store=store, force_stub=False, live=rl).complete(
            role=AIRole.COMPANION.value, capability=None, prompt={"message": "x"}
        )
    assert e429.value.category == "rate_limit"

    bad = OpenAICompatibleClient(transport=_mock_transport(status=200, text="not-json"))
    with pytest.raises(ProviderError) as efmt:
        ConfigurableModelRouter(store=store, force_stub=False, live=bad).complete(
            role=AIRole.COMPANION.value, capability=None, prompt={"message": "x"}
        )
    assert efmt.value.category == "format"


def test_unsupported_provider_raises_not_stub() -> None:
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider="anthropic_raw",
        model_id="claude",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    router = ConfigurableModelRouter(store=store, force_stub=False)
    with pytest.raises(ProviderError) as ei:
        router.complete(
            role=AIRole.COMPANION.value, capability=None, prompt={"message": "x"}
        )
    assert ei.value.category == "config"
