"""Persist settings tables when Postgres DSN is set (TP-28 / TP-31 / TP-32).

Never write domain events. Never log raw API keys.
Write failures raise ``SettingsPersistError`` (no silent swallow).
Hydrate overlays DB rows onto default seeds (never clears the seed table).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

import psycopg
from ailos_domain.ai.model_routes import (
    ModelProfileEntry,
    ModelRouteEntry,
    ModelRouteStore,
)
from ailos_domain.planning.planning_policy import PlanningPolicy

from ailos_api.event_store import database_url

log = logging.getLogger(__name__)


class SettingsPersistError(RuntimeError):
    """Postgres settings write failed — Command layer must return status=error."""


def _log_persist_failure(op: str, exc: BaseException) -> None:
    """Log failure without secrets / DSN passwords / key material."""
    log.error("settings_persist %s failed: %s", op, type(exc).__name__)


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
    except Exception as exc:
        _log_persist_failure("persist_planning_policy", exc)
        raise SettingsPersistError("planning_policy persist failed") from exc


def persist_model_profile(entry: ModelProfileEntry, *, secret: str | None) -> None:
    """Upsert profile; when ``secret`` is set, overwrite the same ``api_key_ref``."""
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
            conn.execute(
                """
                INSERT INTO model_profile (
                    profile_id, display_name, provider, model_id, endpoint, api_key_ref
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (profile_id) DO UPDATE SET
                    display_name = EXCLUDED.display_name,
                    provider = EXCLUDED.provider,
                    model_id = EXCLUDED.model_id,
                    endpoint = EXCLUDED.endpoint,
                    api_key_ref = EXCLUDED.api_key_ref
                """,
                (
                    entry.profile_id,
                    entry.display_name,
                    entry.provider,
                    entry.model_id,
                    entry.endpoint,
                    entry.api_key_ref,
                ),
            )
            conn.commit()
    except Exception as exc:
        _log_persist_failure("persist_model_profile", exc)
        raise SettingsPersistError("model_profile persist failed") from exc


def delete_model_profile(profile_id: str) -> None:
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            conn.execute(
                "DELETE FROM model_profile WHERE profile_id = %s",
                (profile_id,),
            )
            conn.commit()
    except Exception as exc:
        _log_persist_failure("delete_model_profile", exc)
        raise SettingsPersistError("model_profile delete failed") from exc


def persist_model_route(entry: ModelRouteEntry, *, profile: ModelProfileEntry) -> None:
    """Bind role×capability → profile_ref; denormalize profile fields for NOT NULL cols."""
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            cap = entry.capability or ""
            conn.execute(
                """
                INSERT INTO model_route (
                    role, capability, provider, model_id, endpoint, api_key_ref, profile_ref
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (role, capability) DO UPDATE SET
                    provider = EXCLUDED.provider,
                    model_id = EXCLUDED.model_id,
                    endpoint = EXCLUDED.endpoint,
                    api_key_ref = EXCLUDED.api_key_ref,
                    profile_ref = EXCLUDED.profile_ref
                """,
                (
                    entry.role,
                    cap,
                    profile.provider,
                    profile.model_id,
                    profile.endpoint,
                    profile.api_key_ref,
                    entry.profile_ref,
                ),
            )
            conn.commit()
    except Exception as exc:
        _log_persist_failure("persist_model_route", exc)
        raise SettingsPersistError("model_route persist failed") from exc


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
    except Exception as exc:
        _log_persist_failure("persist_crawl_policy", exc)
        raise SettingsPersistError("crawl_policy persist failed") from exc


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
    except Exception as exc:
        _log_persist_failure("persist_idle_windows", exc)
        raise SettingsPersistError("idle_windows persist failed") from exc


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
    except Exception as exc:
        _log_persist_failure("persist_student_profile", exc)
        raise SettingsPersistError("student_profile persist failed") from exc


def load_planning_policy() -> PlanningPolicy | None:
    """Return planning_policy row or None (caller keeps defaults)."""
    dsn = database_url()
    if not dsn:
        return None
    try:
        with psycopg.connect(dsn) as conn:
            row = conn.execute(
                """
                SELECT exam_priority_hours, homework_due_hours
                FROM planning_policy WHERE id = 'default'
                """
            ).fetchone()
    except Exception as exc:
        _log_persist_failure("load_planning_policy", exc)
        return None
    if row is None:
        return None
    return PlanningPolicy(
        exam_priority_hours=float(row[0]),
        homework_due_hours=float(row[1]),
    )


def load_student_profiles() -> dict:
    """Map student_id → StudentProfile from DB (empty dict if none / failure)."""
    from uuid import UUID

    from ailos_domain.student import StudentProfile

    dsn = database_url()
    if not dsn:
        return {}
    try:
        with psycopg.connect(dsn) as conn:
            rows = conn.execute(
                """
                SELECT student_id, enabled_subjects, target_exam, stage,
                       content_packs_enabled
                FROM student_profile
                """
            ).fetchall()
    except Exception as exc:
        _log_persist_failure("load_student_profiles", exc)
        return {}
    out: dict[UUID, StudentProfile] = {}
    for student_id, subjects, exam, stage, packs in rows:
        out[UUID(str(student_id))] = StudentProfile(
            enabled_subjects=frozenset(subjects or []),
            target_exam=str(exam),
            stage=str(stage),
            content_packs_enabled=frozenset(packs or []),
        )
    return out


def load_crawl_policy() -> dict[str, Any] | None:
    """Raw crawl_policy dict for CrawlPolicy.from_dict, or None."""
    dsn = database_url()
    if not dsn:
        return None
    try:
        with psycopg.connect(dsn) as conn:
            row = conn.execute(
                """
                SELECT max_concurrent, request_interval_seconds,
                       max_urls_per_run, enabled
                FROM crawl_policy WHERE id = 'default'
                """
            ).fetchone()
    except Exception as exc:
        _log_persist_failure("load_crawl_policy", exc)
        return None
    if row is None:
        return None
    return {
        "max_concurrent": int(row[0]),
        "request_interval_seconds": float(row[1]),
        "max_urls_per_run": int(row[2]),
        "enabled": bool(row[3]),
    }


def load_idle_windows() -> list[dict[str, Any]] | None:
    """Idle window dicts (start/end/label). None = keep engine defaults; [] = empty."""
    dsn = database_url()
    if not dsn:
        return None
    try:
        with psycopg.connect(dsn) as conn:
            rows = conn.execute(
                """
                SELECT start_local, end_local, label
                FROM crawl_idle_window
                WHERE enabled = true
                ORDER BY start_local
                """
            ).fetchall()
    except Exception as exc:
        _log_persist_failure("load_idle_windows", exc)
        return None
    if not rows:
        # Table empty → treat as "no overlay" so defaults remain (seed night_idle).
        # After an explicit persist of windows, rows are non-empty.
        # Distinguishing "never written" vs "cleared" is not required for AC;
        # empty table keeps defaults.
        return None
    out: list[dict[str, Any]] = []
    for start_local, end_local, label in rows:
        start = start_local
        end = end_local
        if hasattr(start, "isoformat"):
            start = start.isoformat(timespec="minutes")
        if hasattr(end, "isoformat"):
            end = end.isoformat(timespec="minutes")
        out.append({"start": str(start)[:5], "end": str(end)[:5], "label": label})
    return out


def load_model_routes_into(store: ModelRouteStore) -> None:
    """Overlay Postgres profiles + routes onto default seeds (TP-31/32).

    Never clears the seed table. Missing DB / empty table → seeds unchanged.
    """
    dsn = database_url()
    if not dsn:
        return
    try:
        with psycopg.connect(dsn) as conn:
            secrets = {
                r[0]: r[1]
                for r in conn.execute(
                    "SELECT key_ref, secret_value FROM api_key_store"
                ).fetchall()
            }
            try:
                profile_rows = conn.execute(
                    """
                    SELECT profile_id, display_name, provider, model_id, endpoint, api_key_ref
                    FROM model_profile
                    """
                ).fetchall()
            except Exception:
                # Pre-0004 schema — fall back to legacy route-only hydrate.
                profile_rows = []
            try:
                route_rows = conn.execute(
                    """
                    SELECT role, capability, provider, model_id, endpoint,
                           api_key_ref, profile_ref
                    FROM model_route
                    """
                ).fetchall()
            except Exception:
                route_rows = conn.execute(
                    """
                    SELECT role, capability, provider, model_id, endpoint, api_key_ref
                    FROM model_route
                    """
                ).fetchall()
                route_rows = [(*r, None) for r in route_rows]
    except Exception as exc:
        _log_persist_failure("load_model_routes_into", exc)
        return

    for key_ref, secret in secrets.items():
        store.keys.put(secret, key_ref=key_ref)

    for (
        profile_id,
        display_name,
        provider,
        model_id,
        endpoint,
        api_key_ref,
    ) in profile_rows:
        store.profiles[profile_id] = ModelProfileEntry(
            profile_id=profile_id,
            display_name=display_name,
            provider=provider,
            model_id=model_id,
            endpoint=endpoint,
            api_key_ref=api_key_ref,
        )

    if not route_rows:
        return
    for (
        role,
        capability,
        provider,
        model_id,
        endpoint,
        api_key_ref,
        profile_ref,
    ) in route_rows:
        cap = capability or None
        if capability == "":
            cap = None
        pref = profile_ref
        if not pref:
            # Legacy row without profile_ref — materialize a profile in-memory.
            name = role if not cap else f"{role} · {cap}"
            pref = f"legacy-{role}-{cap or 'dialogue'}"
            store.profiles[pref] = ModelProfileEntry(
                profile_id=pref,
                display_name=name,
                provider=provider,
                model_id=model_id,
                endpoint=endpoint,
                api_key_ref=api_key_ref,
            )
        entry = ModelRouteEntry(
            role=role,
            capability=cap,
            profile_ref=pref,
        )
        store.routes[entry.route_key()] = entry
