"""TP-37 startup bootstrap — settings hydrate + event replay into runtimes.

When ``AILOS_DATABASE_URL`` is set, lifespan calls ``bootstrap_on_startup()`` after
migrations so process memory matches Postgres (settings tables + learning_event).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from datetime import UTC, datetime, time
from typing import Any
from uuid import UUID

from ailos_domain.content import CrawlPolicy, IdleWindow
from ailos_domain.emotion.models import SOURCE_HYBRID, SOURCE_RULE, EmotionState
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.mistake.models import Mistake, MistakeState
from ailos_domain.mistake.taxonomy import ErrorType, RootFamily
from ailos_domain.school.models import ExamSchedule, HomeworkItem, HomeworkStatus
from ailos_domain.school.service import EVENT_EXAM_SCHEDULED, EVENT_HOMEWORK_CAPTURED

from ailos_api.event_store import database_url, event_store_mode, get_event_store

log = logging.getLogger(__name__)


def cors_allow_origins() -> list[str]:
    """Parse ``AILOS_CORS_ORIGINS`` (comma-separated). Never returns ``*``.

    Default includes both localhost and 127.0.0.1: browsers treat them as
    distinct origins; Vite / USER_GUIDE bind 127.0.0.1:5173.
    """
    raw = os.environ.get(
        "AILOS_CORS_ORIGINS",
        "http://localhost:5173,http://localhost:5174,"
        "http://127.0.0.1:5173,http://127.0.0.1:5174",
    )
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ]


def should_seed_runtime_demos() -> bool:
    """Demo seeds append events — never seed into a Postgres event log."""
    if os.environ.get("AILOS_SKIP_DEMO_SEED", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }:
        return False
    if event_store_mode() == "postgres":
        return False
    return True


def _as_uuid(value: object | None) -> UUID | None:
    if value is None:
        return None
    if isinstance(value, UUID):
        return value
    return UUID(str(value))


def _as_dt(value: object | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    text = str(value).replace("Z", "+00:00")
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _as_time(value: object) -> time:
    if isinstance(value, time):
        return value
    text = str(value)
    if len(text) == 5:
        return time.fromisoformat(text)
    return time.fromisoformat(text[:8] if len(text) >= 8 else text)


def hydrate_settings_from_db() -> dict[str, Any]:
    """Load five config classes (+ model routes already in SettingsRuntime init)."""
    from ailos_domain.fixtures import ACCOUNT_A_ID, STUDENT_A_ID, student_a_profile
    from ailos_domain.planning.planning_policy import set_planning_policy
    from ailos_domain.student import Student

    from ailos_api.content_runtime import get_content_engine
    from ailos_api.crawl_persist import load_site_sources_into
    from ailos_api.settings_persist import (
        load_crawl_policy,
        load_idle_windows,
        load_model_routes_into,
        load_planning_policy,
        load_student_profiles,
        persist_student_profile,
    )
    from ailos_api.settings_runtime import get_settings_runtime

    summary: dict[str, Any] = {
        "planning_policy": False,
        "student_profiles": 0,
        "model_profiles": 0,
        "crawl_policy": False,
        "idle_windows": 0,
        "site_sources": 0,
    }

    policy = load_planning_policy()
    if policy is not None:
        set_planning_policy(policy)
        summary["planning_policy"] = True

    runtime = get_settings_runtime()
    # Same store as GET /queries/app-settings. Overlay even if SettingsRuntime
    # was first constructed before migrate / DSN (init hydrate would have missed).
    load_model_routes_into(runtime.route_store)
    summary["model_profiles"] = len(runtime.route_store.profiles)
    profiles = load_student_profiles()
    if STUDENT_A_ID not in profiles:
        # P1 trial is one student; empty table must not 500 the settings page.
        seed = student_a_profile()
        try:
            persist_student_profile(
                Student(
                    student_id=STUDENT_A_ID,
                    account_id=ACCOUNT_A_ID,
                    profile=seed,
                ).to_profile_dict()
            )
        except Exception as exc:
            log.error("seed student_profile failed: %s", type(exc).__name__)
        profiles[STUDENT_A_ID] = seed
    for sid, profile in profiles.items():
        runtime._profiles[sid] = profile
    summary["student_profiles"] = len(profiles)

    engine = get_content_engine()
    crawl_raw = load_crawl_policy()
    if crawl_raw is not None:
        engine.set_crawl_policy(CrawlPolicy.from_dict(crawl_raw))
        summary["crawl_policy"] = True

    window_rows = load_idle_windows()
    if window_rows is not None:
        windows = tuple(
            IdleWindow(
                start=_as_time(w["start"]),
                end=_as_time(w["end"]),
                label=w.get("label"),
            )
            for w in window_rows
        )
        engine.set_idle_windows(windows)
        summary["idle_windows"] = len(windows)

    n_sites = load_site_sources_into(engine.registry)
    summary["site_sources"] = n_sites
    return summary


def clear_runtime_registries() -> None:
    """Drop in-memory projections so replay can rebuild deterministically."""
    from ailos_api.emotion_runtime import get_emotion_service
    from ailos_api.mistake_runtime import get_mistake_runtime
    from ailos_api.school_runtime import get_school_runtime

    get_school_runtime().service.registry.exams.clear()
    get_school_runtime().service.registry.homework.clear()
    get_mistake_runtime().service.registry._by_id.clear()
    get_emotion_service().registry._by_student.clear()
    from ailos_api.learning_loop_runtime import reset_learning_loop

    reset_learning_loop()


def apply_event_to_runtimes(event: EventEnvelope) -> None:
    """Fold one learning_event into process-local registries (deterministic)."""
    from ailos_api.learning_loop_runtime import get_learning_loop

    get_learning_loop().apply_event(event)
    et = event.event_type
    payload = dict(event.payload)

    if et == EVENT_EXAM_SCHEDULED:
        from ailos_api.school_runtime import get_school_runtime

        eid = _as_uuid(payload.get("exam_id"))
        at = _as_dt(payload.get("at"))
        subjects = payload.get("subjects") or []
        if eid is None or at is None or not subjects:
            return
        exam = ExamSchedule(
            exam_id=eid,
            student_id=event.student_id,
            exam_type=str(payload.get("exam_type") or "exam"),
            at=at,
            subjects=tuple(str(s) for s in subjects),
            weight=float(payload.get("weight") or 0.5),
        )
        get_school_runtime().service.registry.put_exam(exam)
        return

    if et == EVENT_HOMEWORK_CAPTURED:
        from ailos_api.school_runtime import get_school_runtime

        hid = _as_uuid(payload.get("homework_id"))
        due = _as_dt(payload.get("due_at"))
        refs = payload.get("photo_refs") or []
        if hid is None or due is None or not refs:
            return
        item = HomeworkItem(
            homework_id=hid,
            student_id=event.student_id,
            due_at=due,
            subject=str(payload.get("subject") or "Mathematics"),
            photo_refs=tuple(str(r) for r in refs),
            content_item_id=_as_uuid(payload.get("content_item_id")),
            parsed=bool(payload.get("parsed", False)),
            source_ref=str(payload.get("source_ref") or hid),
            status=HomeworkStatus.OPEN,
        )
        get_school_runtime().service.registry.put_homework(item)
        return

    if et == "EmotionStateUpdated":
        from ailos_api.emotion_runtime import get_emotion_service

        dims = payload.get("dims")
        if not isinstance(dims, dict):
            return
        source = str(payload.get("source") or SOURCE_RULE)
        if source not in {SOURCE_RULE, SOURCE_HYBRID}:
            return
        state = EmotionState(
            student_id=event.student_id,
            confidence=float(dims["confidence"]),
            frustration=float(dims["frustration"]),
            anxiety=float(dims["anxiety"]),
            boredom=float(dims["boredom"]),
            engagement=float(dims["engagement"]),
            source=source,
            ai_proposal=(
                dict(payload["ai_proposal"])
                if isinstance(payload.get("ai_proposal"), dict)
                else None
            ),
            updated_at=event.occurred_at,
            last_event_id=event.event_id,
        )
        get_emotion_service().registry.put(state)
        return

    if et.startswith("Mistake"):
        _apply_mistake_event(event, payload)
        return


def _apply_mistake_event(event: EventEnvelope, payload: dict[str, Any]) -> None:
    from ailos_api.mistake_runtime import get_mistake_runtime

    mid = _as_uuid(payload.get("mistake_id") or payload.get("id"))
    if mid is None:
        return
    reg = get_mistake_runtime().service.registry
    existing = reg.get(mid)
    to_state = str(payload.get("to_state") or payload.get("state") or "Detected")
    try:
        state = MistakeState(to_state)
    except ValueError:
        state = MistakeState.DETECTED

    error_type = None
    if payload.get("error_type"):
        try:
            error_type = ErrorType(str(payload["error_type"]))
        except ValueError:
            error_type = None
    root_family = None
    if payload.get("root_family"):
        try:
            root_family = RootFamily(str(payload["root_family"]))
        except ValueError:
            root_family = None

    kp_ids = tuple(str(k) for k in (payload.get("kp_ids") or ()))
    now = event.occurred_at
    if existing is None:
        mistake = Mistake(
            mistake_id=mid,
            student_id=event.student_id,
            state=state,
            created_at=now,
            updated_at=now,
            last_event_id=event.event_id,
            source_attempt_id=_as_uuid(payload.get("source_attempt_id")),
            image_ref=(
                str(payload["image_ref"]) if payload.get("image_ref") else None
            ),
            ocr_text=str(payload["ocr_text"]) if payload.get("ocr_text") else None,
            error_type=error_type,
            root_family=root_family,
            kp_ids=kp_ids,
            bookmarked=bool(payload.get("bookmarked", False)),
            resolved_at=now if state is MistakeState.RESOLVED else None,
        )
    else:
        updates: dict[str, Any] = {
            "state": state,
            "event_id": event.event_id,
            "updated_at": now,
        }
        if error_type is not None:
            updates["error_type"] = error_type
        if root_family is not None:
            updates["root_family"] = root_family
        if kp_ids:
            updates["kp_ids"] = kp_ids
        if payload.get("ocr_text") is not None:
            updates["ocr_text"] = str(payload["ocr_text"])
            updates["set_ocr_text"] = True
        if state is MistakeState.RESOLVED:
            updates["resolved_at"] = now
            updates["set_resolved_at"] = True
        mistake = existing.with_updates(**updates)
    reg.put(mistake)


def replay_events_into_runtimes(
    store: EventStore | None = None,
) -> dict[str, Any]:
    """Full ordered replay of ``store.list_all()`` into mistake/school/emotion."""
    store = store or get_event_store()
    events: Sequence[EventEnvelope] = store.list_all()
    clear_runtime_registries()
    for event in events:
        apply_event_to_runtimes(event)
    from ailos_api.learning_loop_runtime import get_learning_loop

    get_learning_loop().rebuild_last_feedback_from_events()
    return {"events_applied": len(events)}


def reset_runtimes_for_rebuild() -> None:
    """Drop process singletons (keep EventStore) then reconstruct without demo seeds."""
    os.environ["AILOS_SKIP_DEMO_SEED"] = "1"
    from ailos_api.content_runtime import reset_content_engine
    from ailos_api.emotion_runtime import reset_emotion_service
    from ailos_api.mistake_runtime import reset_mistake_runtime
    from ailos_api.school_runtime import reset_school_runtime
    from ailos_api.settings_runtime import reset_settings_runtime
    from ailos_api.tutor_runtime import reset_tutor_runtime
    from ailos_api.twin_runtime import reset_twin_runtime

    reset_emotion_service()
    reset_content_engine()
    reset_settings_runtime()
    reset_school_runtime()
    reset_mistake_runtime()
    reset_twin_runtime()
    reset_tutor_runtime()


def bootstrap_on_startup(*, dsn: str | None = None) -> dict[str, Any]:
    """Hydrate settings from DB + replay events into runtimes (TP-37).

    Settings hydrate requires ``AILOS_DATABASE_URL``. Event replay always runs
    against the process EventStore (in-memory or Postgres) so restart helpers
    and no-DSN local runs still rebuild mistake/school/emotion registries.
    """
    active_dsn = dsn if dsn is not None else database_url()
    summary: dict[str, Any] = {"hydrated": {}, "replay": {}}
    if active_dsn:
        try:
            summary["hydrated"] = hydrate_settings_from_db()
        except Exception as exc:
            log.error("settings hydrate failed: %s", type(exc).__name__)
            summary["hydrate_error"] = type(exc).__name__
    else:
        log.info("settings hydrate skipped (no AILOS_DATABASE_URL)")

    try:
        summary["replay"] = replay_events_into_runtimes()
        log.info(
            "bootstrap replay applied %s events",
            summary["replay"].get("events_applied", 0),
        )
    except Exception as exc:
        log.error("event replay failed: %s", type(exc).__name__)
        summary["replay_error"] = type(exc).__name__
    return summary


def simulate_process_restart() -> dict[str, Any]:
    """Test helper: keep EventStore + DB, rebuild all runtimes via bootstrap."""
    reset_runtimes_for_rebuild()
    return bootstrap_on_startup()
