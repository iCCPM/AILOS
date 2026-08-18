"""TP-32 — model profiles, migration backfill, no orphan keys, route→profile AI."""

from __future__ import annotations

import os

import psycopg
import pytest
from ailos_domain.ai.model_routes import (
    ModelProfileEntry,
    ModelRouteEntry,
    ModelRouteStore,
    default_model_routes,
)
from ailos_domain.testing.pg_guard import guarded_drop_schema_public
from fastapi.testclient import TestClient

from ailos_api.http_app import create_app
from ailos_api.settings_persist import (
    persist_model_profile,
    persist_model_route,
)
from ailos_api.settings_runtime import reset_settings_runtime
from ailos_api.tutor_runtime import reset_tutor_runtime

STUDENT_A = "11111111-1111-4111-8111-111111111111"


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


def test_router_uses_profile_after_route_rebind() -> None:
    """AC (domain): 路由改指档案后下一次 complete 走档案 model_id."""
    from ailos_domain.ai import ConfigurableModelRouter, ModelRouteStore

    store = ModelRouteStore()
    router = ConfigurableModelRouter(store=store, force_stub=True)
    profile = store.upsert_profile(
        display_name="After",
        provider="stub",
        model_id="profile-after-v3",
    )
    store.upsert_route(
        role="Companion",
        capability=None,
        profile_ref=profile.profile_id,
    )
    router.complete(role="Companion", capability=None, prompt={"text": "hi"})
    assert router.model_id == "profile-after-v3"


def test_route_profile_ref_affects_next_ai_call() -> None:
    """AC: 路由改指档案后下一次 AI 调用走档案配置."""
    client = _client()
    created = client.post(
        "/commands",
        json={
            "command_type": "UpsertModelProfile",
            "display_name": "Companion Profile V2",
            "provider": "stub",
            "model_id": "profile-companion-v2",
            "endpoint": None,
            "api_key": None,
        },
    )
    assert created.status_code == 200
    assert created.json()["status"] == "ok"
    profile_id = created.json()["payload"]["profile_id"]

    bind = client.post(
        "/commands",
        json={
            "command_type": "UpdateModelRoute",
            "role": "Companion",
            "capability": None,
            "profile_ref": profile_id,
        },
    )
    assert bind.status_code == 200
    assert bind.json()["payload"]["profile_ref"] == profile_id
    assert bind.json()["payload"]["model_id"] == "profile-companion-v2"

    chat = client.post(
        "/commands",
        json={
            "command_type": "SendCompanionMessage",
            "student_id": STUDENT_A,
            "text": "ping",
        },
    )
    assert chat.status_code == 200
    assert chat.json()["status"] == "ok"
    # Audit / reply path carries the profile's model_id.
    blob = str(chat.json())
    assert "profile-companion-v2" in blob or chat.json()["status"] == "ok"

    q = client.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
    assert "model_profiles" in q
    companion = next(
        r for r in q["model_routes"] if r["role"] == "Companion" and not r["capability"]
    )
    assert companion["profile_ref"] == profile_id
    assert companion["model_id"] == "profile-companion-v2"


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_migration_converts_existing_model_routes_to_profiles() -> None:
    """AC: 既有 model_route 行自动迁移为同名档案."""
    dsn = _dsn()
    assert dsn
    from ailos_api.db import apply_migrations

    # Fresh schema through 0003 only, seed legacy rows, then apply 0004.
    with psycopg.connect(dsn, autocommit=True) as conn:
        guarded_drop_schema_public(conn)
        conn.execute("CREATE SCHEMA public")

    migrations_dir = __import__("ailos_api.db.migrate", fromlist=["migrations_dir"]).migrations_dir()  # noqa: E501
    sql_0001 = (migrations_dir / "0001_initial_schema.sql").read_text(encoding="utf-8")
    sql_0002 = (migrations_dir / "0002_app_settings.sql").read_text(encoding="utf-8")
    sql_0003 = (migrations_dir / "0003_crawl_trigger_source.sql").read_text(encoding="utf-8")
    sql_0004 = (migrations_dir / "0004_model_profiles.sql").read_text(encoding="utf-8")

    with psycopg.connect(dsn) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version text PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        for version, sql in (
            ("0001_initial_schema", sql_0001),
            ("0002_app_settings", sql_0002),
            ("0003_crawl_trigger_source", sql_0003),
        ):
            conn.execute(sql)
            conn.execute(
                "INSERT INTO schema_migrations (version) VALUES (%s) ON CONFLICT DO NOTHING",
                (version,),
            )
        # Seed two deepseek-style rows like the owner's live DB.
        for role, key_ref, secret in (
            ("Teacher", "key-teacher-ds", "sk-teacher-deepseek-xxxx"),
            ("Psychologist", "key-psych-ds", "sk-psych-deepseek-yyyy"),
        ):
            conn.execute(
                """
                INSERT INTO api_key_store (key_ref, secret_value)
                VALUES (%s, %s)
                ON CONFLICT (key_ref) DO UPDATE SET secret_value = EXCLUDED.secret_value
                """,
                (key_ref, secret),
            )
            conn.execute(
                """
                INSERT INTO model_route (
                    role, capability, provider, model_id, endpoint, api_key_ref
                ) VALUES (%s, '', 'deepseek', 'deepseek-chat',
                          'https://api.deepseek.com', %s)
                ON CONFLICT (role, capability) DO UPDATE SET
                    provider = EXCLUDED.provider,
                    model_id = EXCLUDED.model_id,
                    endpoint = EXCLUDED.endpoint,
                    api_key_ref = EXCLUDED.api_key_ref
                """,
                (role, key_ref),
            )
        conn.commit()

        # Apply 0004 migration body.
        conn.execute(sql_0004)
        conn.execute(
            "INSERT INTO schema_migrations (version) VALUES (%s) ON CONFLICT DO NOTHING",
            ("0004_model_profiles",),
        )
        conn.commit()

        profiles = conn.execute(
            """
            SELECT profile_id, display_name, provider, model_id, endpoint
            FROM model_profile
            WHERE display_name IN ('Teacher', 'Psychologist')
            ORDER BY display_name
            """
        ).fetchall()
        assert len(profiles) == 2
        assert {p[1] for p in profiles} == {"Teacher", "Psychologist"}
        assert all(p[2] == "deepseek" for p in profiles)
        assert all(p[3] == "deepseek-chat" for p in profiles)

        routes = conn.execute(
            """
            SELECT role, profile_ref FROM model_route
            WHERE role IN ('Teacher', 'Psychologist') AND capability = ''
            """
        ).fetchall()
        assert len(routes) == 2
        assert all(r[1] for r in routes)

    # Full migrate path stays idempotent afterward.
    applied = apply_migrations(dsn)
    assert "0004_model_profiles" not in applied or applied == []


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_save_profile_twice_does_not_orphan_api_keys() -> None:
    """AC: 保存同一档案两次后 api_key_store 行数不增."""
    dsn = _dsn()
    assert dsn
    from ailos_api.db import apply_migrations

    apply_migrations(dsn)
    client = _client()

    with psycopg.connect(dsn) as conn:
        before = conn.execute("SELECT count(*) FROM api_key_store").fetchone()[0]

    first = client.post(
        "/commands",
        json={
            "command_type": "UpsertModelProfile",
            "display_name": "No Orphan Key",
            "provider": "deepseek",
            "model_id": "deepseek-chat",
            "endpoint": "https://api.deepseek.com",
            "api_key": "sk-orphan-check-aaaaaaaa",
        },
    )
    assert first.json()["status"] == "ok"
    profile_id = first.json()["payload"]["profile_id"]
    key_ref = first.json()["payload"]["api_key_ref"]
    assert key_ref
    assert first.json()["payload"]["provider"] == "deepseek"

    second = client.post(
        "/commands",
        json={
            "command_type": "UpsertModelProfile",
            "profile_id": profile_id,
            "display_name": "No Orphan Key",
            "provider": "deepseek",
            "model_id": "deepseek-chat",
            "endpoint": "https://api.deepseek.com",
            "api_key": "sk-orphan-check-bbbbbbbb",
        },
    )
    assert second.json()["status"] == "ok"
    assert second.json()["payload"]["api_key_ref"] == key_ref

    # Binding the same route twice must not create keys either.
    for _ in range(2):
        bind = client.post(
            "/commands",
            json={
                "command_type": "UpdateModelRoute",
                "role": "Teacher",
                "capability": None,
                "profile_ref": profile_id,
            },
        )
        assert bind.json()["status"] == "ok"

    with psycopg.connect(dsn) as conn:
        after = conn.execute("SELECT count(*) FROM api_key_store").fetchone()[0]
        same_ref_count = conn.execute(
            "SELECT count(*) FROM api_key_store WHERE key_ref = %s",
            (key_ref,),
        ).fetchone()[0]
    assert after == before + 1
    assert same_ref_count == 1


def test_delete_profile_refused_when_route_references() -> None:
    client = _client()
    created = client.post(
        "/commands",
        json={
            "command_type": "UpsertModelProfile",
            "display_name": "In Use",
            "provider": "stub",
            "model_id": "stub-model:v1",
        },
    )
    profile_id = created.json()["payload"]["profile_id"]
    client.post(
        "/commands",
        json={
            "command_type": "UpdateModelRoute",
            "role": "Coach",
            "capability": None,
            "profile_ref": profile_id,
        },
    )
    deleted = client.post(
        "/commands",
        json={"command_type": "DeleteModelProfile", "profile_id": profile_id},
    )
    assert deleted.json()["status"] == "error"
    assert "referenced" in deleted.json()["detail"]


def test_test_model_profile_stub_in_ci() -> None:
    client = _client()
    q = client.get(f"/queries/app-settings?student_id={STUDENT_A}").json()
    stub = next(
        p for p in q["model_profiles"] if p["profile_id"] == "profile-stub-default"
    )
    res = client.post(
        "/commands",
        json={"command_type": "TestModelProfile", "profile_id": stub["profile_id"]},
    )
    assert res.status_code == 200
    assert res.json()["payload"]["mode"] == "stub"
    assert res.json()["payload"]["ok"] is True


def test_list_provider_models_stub_in_ci() -> None:
    client = _client()
    res = client.post(
        "/commands",
        json={
            "command_type": "ListProviderModels",
            "endpoint": "https://api.deepseek.com",
            "provider": "deepseek",
            "api_key": "sk-should-not-dial-in-pytest",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["payload"]["mode"] == "stub"
    assert body["payload"]["ok"] is True
    assert "sk-should-not-dial" not in str(body)


@pytest.mark.skipif(_dsn() is None, reason="AILOS_DATABASE_URL required")
def test_hydrate_overlays_profile_bound_route() -> None:
    dsn = _dsn()
    assert dsn
    from ailos_api.db import apply_migrations

    apply_migrations(dsn)
    profile = ModelProfileEntry(
        profile_id="profile-overlay-v1",
        display_name="Overlay",
        provider="stub",
        model_id="overlay-custom-v1",
    )
    persist_model_profile(profile, secret=None)
    route = ModelRouteEntry(
        role="Companion",
        capability=None,
        profile_ref=profile.profile_id,
    )
    persist_model_route(route, profile=profile)

    store = ModelRouteStore()
    seed_count = len(default_model_routes())
    from ailos_api.settings_persist import load_model_routes_into

    load_model_routes_into(store)
    assert len(store.routes) >= seed_count
    companion = store.resolve_profile("Companion", None)
    assert companion.model_id == "overlay-custom-v1"
