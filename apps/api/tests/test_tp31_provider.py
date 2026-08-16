"""TP-31 — settings still stub in CI; upsert openai_compatible persists without key leak."""

from __future__ import annotations

import json
import os

import pytest
from fastapi.testclient import TestClient

from ailos_api.http_app import create_app
from ailos_api.settings_runtime import reset_settings_runtime
from ailos_api.tutor_runtime import reset_tutor_runtime

STUDENT_A = "11111111-1111-4111-8111-111111111111"


def _client() -> TestClient:
    reset_settings_runtime()
    reset_tutor_runtime()
    dsn = os.environ.get("AILOS_DATABASE_URL", "").strip()
    if dsn:
        from ailos_api.db import apply_migrations

        apply_migrations(dsn)
    return TestClient(create_app())


def test_ci_test_connection_remains_stub_mode() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={"command_type": "TestModelRoute", "role": "Teacher", "capability": None},
    )
    assert res.status_code == 200
    payload = res.json()["payload"]
    # pytest sets PYTEST_CURRENT_TEST → force_stub; stub provider also stubs.
    assert payload["mode"] == "stub"
    assert payload["ok"] is True


def test_upsert_openai_compatible_route_masks_key() -> None:
    client = _client()
    secret = "sk-tp31-SECRET-do-not-leak-9999"
    upd = client.post(
        "/commands",
        json={
            "command_type": "UpdateModelRoute",
            "role": "Companion",
            "capability": None,
            "provider": "openai_compatible",
            "model_id": "deepseek-chat",
            "endpoint": "https://api.deepseek.com",
            "api_key": secret,
        },
    )
    assert upd.status_code == 200
    body = upd.json()
    assert body["payload"]["provider"] == "openai_compatible"
    assert body["payload"]["endpoint"] == "https://api.deepseek.com"
    assert secret not in json.dumps(body)
    assert body["payload"]["api_key_masked"] is not None
    assert secret not in body["payload"]["api_key_masked"]

    # Under pytest, force_stub still blocks live dial (CI 零外网).
    probe = client.post(
        "/commands",
        json={
            "command_type": "TestModelRoute",
            "role": "Companion",
            "capability": None,
        },
    )
    assert probe.status_code == 200
    assert probe.json()["payload"]["mode"] == "stub"
    assert secret not in json.dumps(probe.json())


def test_runtime_openai_compatible_probe_is_live_not_fake_ok(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without force_stub, openai_compatible connection test must dial (or fail for real)."""
    from ailos_domain.ai import (
        ConfigurableModelRouter,
        ModelRouteStore,
        OpenAICompatibleClient,
        PROVIDER_OPENAI_COMPATIBLE,
    )
    import httpx

    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(401, json={"error": "bad key"})

    store = ModelRouteStore()
    store.upsert(
        role="Companion",
        capability=None,
        provider=PROVIDER_OPENAI_COMPATIBLE,
        model_id="deepseek-chat",
        endpoint="https://llm.mock.test",
        api_key="sk-runtime-probe-key-xxxxx",
    )
    router = ConfigurableModelRouter(
        store=store,
        force_stub=False,
        live=OpenAICompatibleClient(transport=httpx.MockTransport(handler)),
    )
    monkeypatch.setattr(
        "ailos_api.settings_runtime.resolve_ai_force_stub",
        lambda: False,
    )
    result = router.test_connection(role="Companion", capability=None)
    assert result["mode"] == "live"
    assert result["ok"] is False
    assert result["error_category"] == "auth"
    assert result["detail"] != "connection_test_stub_ok"
    assert calls, "expected a real probe request"
