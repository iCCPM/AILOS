"""Persist settings tables when Postgres DSN is set (TP-28).

Never write domain events. Never log raw API keys.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import psycopg
from ailos_domain.ai.model_routes import ModelRouteEntry, ModelRouteStore
from ailos_domain.planning.planning_policy import PlanningPolicy

from ailos_api.event_store import database_url


def persist_planning_policy(policy: PlanningPolicy) -> None:
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            conn.execute(
                """
                INSERT INTO planning_policy (id, exam_priority_hours, homework_due_hours)
                VALUES ('default', %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    exam_priority_hours = EXCLUDED.exam_priority_hours,
                    homework_due_hours = EXCLUDED.homework_due_hours
                """,
                (policy.exam_priority_hours, policy.homework_due_hours),
            )
            conn.commit()
    except Exception:
        # Memory remains source of truth when migrate not yet applied in test client.
        return


def persist_model_route(entry: ModelRouteEntry, *, secret: str | None) -> None:
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            if secret is not None and entry.api_key_ref:
                conn.execute(
                    """
                    INSERT INTO api_key_store (key_ref, secret_value)
                    VALUES (%s, %s)
                    ON CONFLICT (key_ref) DO UPDATE SET secret_value = EXCLUDED.secret_value
                    """,
                    (entry.api_key_ref, secret),
                )
            cap = entry.capability or ""
            conn.execute(
                """
                INSERT INTO model_route (
                    role, capability, provider, model_id, endpoint, api_key_ref
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (role, capability) DO UPDATE SET
                    provider = EXCLUDED.provider,
                    model_id = EXCLUDED.model_id,
                    endpoint = EXCLUDED.endpoint,
                    api_key_ref = EXCLUDED.api_key_ref
                """,
                (
                    entry.role,
                    cap,
                    entry.provider,
                    entry.model_id,
                    entry.endpoint,
                    entry.api_key_ref,
                ),
            )
            conn.commit()
    except Exception:
        return


def persist_crawl_policy(policy: dict[str, Any]) -> None:
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            conn.execute(
                """
                INSERT INTO crawl_policy (
                    id, max_concurrent, request_interval_seconds, max_urls_per_run, enabled
                ) VALUES ('default', %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    max_concurrent = EXCLUDED.max_concurrent,
                    request_interval_seconds = EXCLUDED.request_interval_seconds,
                    max_urls_per_run = EXCLUDED.max_urls_per_run,
                    enabled = EXCLUDED.enabled
                """,
                (
                    policy["max_concurrent"],
                    policy["request_interval_seconds"],
                    policy["max_urls_per_run"],
                    policy["enabled"],
                ),
            )
            conn.commit()
    except Exception:
        return


def persist_idle_windows(windows: Sequence[dict[str, Any]]) -> None:
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            conn.execute("DELETE FROM crawl_idle_window")
            for w in windows:
                conn.execute(
                    """
                    INSERT INTO crawl_idle_window (id, start_local, end_local, label, enabled)
                    VALUES (gen_random_uuid(), %s::time, %s::time, %s, true)
                    """,
                    (w["start"], w["end"], w.get("label")),
                )
            conn.commit()
    except Exception:
        return


def persist_student_profile(profile: dict[str, Any]) -> None:
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            conn.execute(
                """
                INSERT INTO student_profile (
                    student_id, enabled_subjects, target_exam, stage, content_packs_enabled
                ) VALUES (%s::uuid, %s, %s, %s, %s)
                ON CONFLICT (student_id) DO UPDATE SET
                    enabled_subjects = EXCLUDED.enabled_subjects,
                    target_exam = EXCLUDED.target_exam,
                    stage = EXCLUDED.stage,
                    content_packs_enabled = EXCLUDED.content_packs_enabled
                """,
                (
                    profile["student_id"],
                    list(profile["enabled_subjects"]),
                    profile["target_exam"],
                    profile["stage"],
                    list(profile["content_packs_enabled"]),
                ),
            )
            conn.commit()
    except Exception:
        return

def load_model_routes_into(store: ModelRouteStore) -> None:
    """Optional hydrate from Postgres (best-effort; memory seeds remain if empty)."""
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            rows = conn.execute(
                """
                SELECT role, capability, provider, model_id, endpoint, api_key_ref
                FROM model_route
                """
            ).fetchall()
            secrets = {
                r[0]: r[1]
                for r in conn.execute(
                    "SELECT key_ref, secret_value FROM api_key_store"
                ).fetchall()
            }
    except Exception:
        return
    if not rows:
        return
    store.routes.clear()
    store.keys.clear()
    for role, capability, provider, model_id, endpoint, api_key_ref in rows:
        cap = capability or None
        if capability == "":
            cap = None
        if api_key_ref and api_key_ref in secrets:
            store.keys.put(secrets[api_key_ref], key_ref=api_key_ref)
        entry = ModelRouteEntry(
            role=role,
            capability=cap,
            provider=provider,
            model_id=model_id,
            endpoint=endpoint,
            api_key_ref=api_key_ref,
        )
        store.routes[entry.route_key()] = entry
