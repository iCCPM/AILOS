"""TP-31 supplemental — hydrate overlay, persist errors, PG isolation."""

from __future__ import annotations

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from ailos_api.http_app import create_app
from ailos_api.settings_persist import (
    load_model_routes_into,
    persist_model_profile,
    persist_model_route,
)
from ailos_api.settings_runtime import reset_settings_runtime
from ailos_api.tutor_runtime import reset_tutor_runtime
from ailos_domain.ai.model_routes import (
    ModelProfileEntry,
    ModelRouteEntry,
    ModelRouteStore,
    default_model_routes,
)


def _dsn() -> str | None:
    return os.environ.get("AILOS_DATABASE_URL", "").strip() or None


def _client() -> TestClient:
    reset_settings_runtime()
    reset_tutor_runtime()
    dsn = _dsn()
    if dsn:
        from ailos_api.db import apply_migrations

        apply_migrations(dsn)
    return TestClient(create_app())


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_hydrate_overlays_db_row_without_clearing_seeds() -> None:
    """AC: DB has 1 custom row → seeds remain; custom route_key overrides."""
    dsn = _dsn()
    assert dsn
    from ailos_api.db import apply_migrations

    apply_migrations(dsn)
    custom_profile = ModelProfileEntry(
        profile_id="profile-overlay-custom",
        display_name="Overlay Custom",
        provider="stub",
        model_id="overlay-custom-v1",
        endpoint=None,
        api_key_ref=None,
    )
    persist_model_profile(custom_profile, secret=None)
    custom = ModelRouteEntry(
        role="Companion",
        capability=None,
        profile_ref=custom_profile.profile_id,
    )
    persist_model_route(custom, profile=custom_profile)

    store = ModelRouteStore()
    seed_count = len(default_model_routes())
    assert len(store.routes) == seed_count
    load_model_routes_into(store)

    assert len(store.routes) >= seed_count
    # All seed route_keys still present (custom overlays Companion dialogue).
    for seed in default_model_routes():
        assert seed.route_key() in store.routes
    companion = store.resolve_profile("Companion", None)
    assert companion.model_id == "overlay-custom-v1"
    # Unrelated seed role untouched.
    teacher = store.resolve_profile("Teacher", None)
    assert teacher.model_id == "stub-model:v1"


def test_update_model_route_persist_failure_returns_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AC: DB unreachable → Command status=error (not fake ok)."""
    # Keep a truthy DSN so persist_model_route attempts a write; do not point
    # lifespan migrations at a black hole (would hang). Fail only the persist path.
    if not os.environ.get("AILOS_DATABASE_URL", "").strip():
        monkeypatch.setenv(
            "AILOS_DATABASE_URL",
            "postgresql://ailos:ailos@localhost:54329/ailos_persist_fail_probe",
        )

    def _boom(*_a, **_k):  # noqa: ANN001
        raise OSError("simulated db unreachable")

    monkeypatch.setattr("ailos_api.settings_persist.psycopg.connect", _boom)
    reset_settings_runtime()
    reset_tutor_runtime()
    client = TestClient(create_app())
    res = client.post(
        "/commands",
        json={
            "command_type": "UpdateModelRoute",
            "role": "Companion",
            "capability": None,
            "provider": "stub",
            "model_id": "should-fail-persist",
            "api_key": None,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "error"
    assert "persist" in body["detail"]
    assert body["status"] != "ok"


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_pg_suite_uses_temp_database_not_shared_ailos() -> None:
    """AC: pytest process is redirected to ailos_test_* ; DEV URL preserved."""
    assert os.environ.get("AILOS_PG_ISOLATED") == "1"
    current = os.environ["AILOS_DATABASE_URL"]
    assert "ailos_test_" in current
    dev = os.environ.get("AILOS_DATABASE_URL_DEV", "")
    from ailos_domain.testing.pg_guard import TEST_DB_PREFIX, database_name

    current_name = database_name(current)
    dev_name = database_name(dev)
    assert current_name.startswith(TEST_DB_PREFIX)
    assert dev_name
    assert not dev_name.startswith(TEST_DB_PREFIX)
    assert current_name != dev_name


@pytest.mark.skipif(
    not os.environ.get("AILOS_DATABASE_URL_DEV", "").strip(),
    reason="isolation bootstrap did not capture DEV DSN",
)
def test_dev_ailos_has_no_test_model_route_residue() -> None:
    """AC: shared development DB model_route / api_key_store free of suite markers."""
    markers = ["settings-companion-v9", "overlay-custom-v1"]
    with psycopg.connect(os.environ["AILOS_DATABASE_URL_DEV"]) as conn:
        try:
            rows = conn.execute(
                "SELECT model_id FROM model_route WHERE model_id = ANY(%s)",
                (markers,),
            ).fetchall()
            key_rows = conn.execute(
                """
                SELECT key_ref FROM api_key_store
                WHERE secret_value ILIKE '%NEVER-LEAK%'
                   OR secret_value ILIKE 'sk-test-%'
                   OR secret_value ILIKE 'sk-tp31-%'
                   OR secret_value ILIKE '%do-not-leak%'
                """
            ).fetchall()
        except Exception:
            rows = []
            key_rows = []
    assert rows == [], f"dev model_route residue: {rows}"
    assert key_rows == [], f"dev api_key_store residue: {key_rows}"
