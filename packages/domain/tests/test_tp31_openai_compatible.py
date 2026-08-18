"""TP-31 — OpenAI-compatible provider, live dial, CI zero-network."""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import httpx
import pytest

from ailos_domain.ai import (
    PROVIDER_OPENAI_COMPATIBLE,
    AIRole,
    CapabilityAwareStubRouter,
    ConfigurableModelRouter,
    ModelRouteStore,
    OpenAICompatibleClient,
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


def test_prompt_to_messages_includes_history_turns() -> None:
    from ailos_domain.ai.openai_compatible import prompt_to_messages

    msgs = prompt_to_messages(
        {
            "text": "我叫什么？",
            "history": [
                {"role": "user", "content": "我叫小明"},
                {"role": "assistant", "content": "你好小明"},
            ],
        },
        role="Companion",
        capability=None,
    )
    assert msgs[0]["role"] == "system"
    assert msgs[1] == {"role": "user", "content": "我叫小明"}
    assert msgs[2] == {"role": "assistant", "content": "你好小明"}
    assert msgs[3] == {"role": "user", "content": "我叫什么？"}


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


def test_models_list_url_join() -> None:
    from ailos_domain.ai.openai_compatible import models_list_url

    assert models_list_url("https://api.example.com") == "https://api.example.com/v1/models"
    assert models_list_url("https://api.example.com/v1") == "https://api.example.com/v1/models"
    assert models_list_url("https://api.example.com/v1/models") == (
        "https://api.example.com/v1/models"
    )
    # Docs often paste the full chat completions URL — must still resolve /models.
    assert models_list_url("https://opencode.ai/zen/go/v1/chat/completions") == (
        "https://opencode.ai/zen/go/v1/models"
    )
    assert models_list_url("https://opencode.ai/zen/go/v1/responses") == (
        "https://opencode.ai/zen/go/v1/models"
    )


def test_list_models_returns_sorted_ids() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.method == "GET"
        assert str(request.url).endswith("/v1/models")
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": "deepseek-reasoner"},
                    {"id": "deepseek-chat"},
                    {"id": "deepseek-chat"},
                ]
            },
        )

    client = OpenAICompatibleClient(transport=httpx.MockTransport(handler))
    listed = client.list_models(endpoint=MOCK_HOST, api_key=SECRET)
    assert listed["ok"] is True
    assert listed["model_ids"] == ["deepseek-chat", "deepseek-reasoner"]
    assert calls and SECRET in calls[0].headers.get("Authorization", "")
    assert SECRET not in json.dumps(listed)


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


def test_vendor_provider_dials_openai_compatible_wire() -> None:
    """AC: provider is product id (deepseek/kimi/…); wire is chat completions."""
    calls: list[httpx.Request] = []
    client = OpenAICompatibleClient(
        transport=_mock_transport(
            status=200,
            payload=_chat_ok_payload({"message": "ok"}),
            calls=calls,
        )
    )
    for vendor in ("deepseek", "kimi", "OpenCode Go", "openai_compatible"):
        calls.clear()
        store = ModelRouteStore()
        store.upsert(
            role=AIRole.COMPANION.value,
            capability=None,
            provider=vendor,
            model_id="chat-model",
            endpoint=MOCK_HOST,
            api_key=SECRET,
        )
        router = ConfigurableModelRouter(store=store, force_stub=False, live=client)
        out = router.complete(
            role=AIRole.COMPANION.value, capability=None, prompt={"message": "x"}
        )
        assert isinstance(out, dict)
        assert calls, f"expected dial for provider={vendor!r}"
        profile = store.resolve_profile(AIRole.COMPANION.value, None)
        assert profile.provider == vendor.strip().lower().replace(" ", "_").replace(
            "-", "_"
        )


def test_stub_provider_never_dials() -> None:
    calls: list[httpx.Request] = []
    client = OpenAICompatibleClient(
        transport=_mock_transport(status=200, payload=_chat_ok_payload("x"), calls=calls)
    )
    store = ModelRouteStore()
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider="stub",
        model_id="stub-model:v1",
        endpoint=MOCK_HOST,
        api_key=SECRET,
    )
    router = ConfigurableModelRouter(store=store, force_stub=False, live=client)
    router.complete(
        role=AIRole.COMPANION.value, capability=None, prompt={"message": "x"}
    )
    assert calls == []
