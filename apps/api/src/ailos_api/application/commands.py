"""Command dispatch — Interface envelopes → tutor / content / emotion handlers.

Known ``command_type`` values align with ``packages/contracts`` commands.ts.
Teacher / Examiner / Companion never write Mastery / Evidence.
Content commands never auto-publish AI drafts.
Emotion commands never allow AI to UPDATE dims without behavior evidence.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from ailos_domain.content import SiteSourceError, SourceLayer

# Contract command_type literals (packages/contracts/src/commands.ts).
KNOWN_COMMAND_TYPES: frozenset[str] = frozenset(
    {
        "StartNextAction",
        "OpenMistake",
        "SendCompanionMessage",
        "RequestTeaching",
        "RequestImageTeaching",
        "RequestExamItem",
        "AddSiteSource",
        "RemoveSiteSource",
        "IngestContentPaste",
        "UpdateSiteSourceSmartExtract",
        "RunSmartExtract",
        "UpdateCrawlPolicy",
        "UpdateModelRoute",
        "UpsertModelProfile",
        "DeleteModelProfile",
        "UpdateStudentProfile",
        "UpdatePlanningPolicy",
        "TestModelProfile",
        "ListProviderModels",
        "TestModelRoute",
        "DiscoverSiteSources",
        "ConfirmDiscoveredSiteSource",
        "SetCrawlSchedulerEnabled",
        "TriggerCrawlOnce",
        "ApplyEmotionBehavior",
        "CommitEmotionProposal",
        "CaptureMistakePhoto",
        "ScheduleExam",
        "CaptureHomework",
        "CreateAndActivateGoal",
        "SubmitNextActionAnswer",
    }
)

REQUIRED_FIELDS: dict[str, frozenset[str]] = {
    "StartNextAction": frozenset({"command_type", "student_id", "plan_item_id"}),
    "OpenMistake": frozenset({"command_type", "student_id", "mistake_id"}),
    "SendCompanionMessage": frozenset({"command_type", "student_id", "text"}),
    "RequestTeaching": frozenset(
        {"command_type", "student_id", "topic", "knowledge_point_ids"}
    ),
    "RequestImageTeaching": frozenset(
        {"command_type", "student_id", "image_ref"}
    ),
    "RequestExamItem": frozenset(
        {"command_type", "student_id", "knowledge_point_ids"}
    ),
    "AddSiteSource": frozenset({"command_type", "name", "base_url"}),
    "RemoveSiteSource": frozenset({"command_type", "site_source_id"}),
    "IngestContentPaste": frozenset({"command_type", "text"}),
    "UpdateSiteSourceSmartExtract": frozenset(
        {"command_type", "site_source_id", "smart_extract"}
    ),
    "RunSmartExtract": frozenset({"command_type", "site_source_id"}),
    "UpdateCrawlPolicy": frozenset({"command_type"}),
    # TP-32 prefers profile_ref; legacy provider+model_id still accepted by runtime.
    "UpdateModelRoute": frozenset({"command_type", "role"}),
    "UpsertModelProfile": frozenset(
        {"command_type", "display_name", "provider", "model_id"}
    ),
    "DeleteModelProfile": frozenset({"command_type", "profile_id"}),
    "UpdateStudentProfile": frozenset({"command_type", "student_id"}),
    "UpdatePlanningPolicy": frozenset({"command_type"}),
    "TestModelProfile": frozenset({"command_type", "profile_id"}),
    "ListProviderModels": frozenset({"command_type", "endpoint"}),
    "TestModelRoute": frozenset({"command_type", "role"}),
    "DiscoverSiteSources": frozenset({"command_type", "query"}),
    "ConfirmDiscoveredSiteSource": frozenset({"command_type", "discovery_id"}),
    "SetCrawlSchedulerEnabled": frozenset({"command_type", "enabled"}),
    "TriggerCrawlOnce": frozenset({"command_type"}),
    "ApplyEmotionBehavior": frozenset(
        {"command_type", "student_id", "signals", "behavior_event_ids"}
    ),
    "CommitEmotionProposal": frozenset(
        {"command_type", "student_id", "proposal", "behavior_event_ids"}
    ),
    "CaptureMistakePhoto": frozenset(
        {"command_type", "student_id", "image_ref"}
    ),
    "ScheduleExam": frozenset(
        {"command_type", "student_id", "exam_type", "at", "subjects", "weight"}
    ),
    "CaptureHomework": frozenset(
        {
            "command_type",
            "student_id",
            "photo_refs",
            "due_at",
            "subject",
        }
    ),
    "CreateAndActivateGoal": frozenset({"command_type", "student_id"}),
    "SubmitNextActionAnswer": frozenset(
        {"command_type", "student_id", "assessment_id", "item_id", "response"}
    ),
}

_DEFERRED = frozenset()
_CONTENT_COMMANDS = frozenset(
    {
        "AddSiteSource",
        "RemoveSiteSource",
        "IngestContentPaste",
        "UpdateSiteSourceSmartExtract",
        "RunSmartExtract",
        "UpdateCrawlPolicy",
        "DiscoverSiteSources",
        "ConfirmDiscoveredSiteSource",
        "SetCrawlSchedulerEnabled",
        "TriggerCrawlOnce",
    }
)
_SETTINGS_COMMANDS = frozenset(
    {
        "UpdateModelRoute",
        "UpsertModelProfile",
        "DeleteModelProfile",
        "UpdateStudentProfile",
        "UpdatePlanningPolicy",
        "TestModelProfile",
        "ListProviderModels",
        "TestModelRoute",
    }
)
_TUTOR_COMMANDS = frozenset(
    {
        "SendCompanionMessage",
        "RequestTeaching",
        "RequestImageTeaching",
        "RequestExamItem",
    }
)
_EMOTION_COMMANDS = frozenset(
    {
        "ApplyEmotionBehavior",
        "CommitEmotionProposal",
    }
)
_SCHOOL_COMMANDS = frozenset(
    {
        "ScheduleExam",
        "CaptureHomework",
    }
)


class CommandRejected(ValueError):
    """Envelope failed boundary validation (unknown type or missing fields)."""


class CommandNotImplementedError(RuntimeError):
    """Command type is recognized but business handler belongs to a later TP."""


@dataclass(frozen=True, slots=True)
class CommandResult:
    """Application acknowledgement — may include tutor/content payload."""

    status: str
    command_type: str
    detail: str
    payload: Mapping[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "status": self.status,
            "command_type": self.command_type,
            "detail": self.detail,
        }
        if self.payload is not None:
            out["payload"] = dict(self.payload)
        return out


def dispatch_command(payload: Mapping[str, Any]) -> CommandResult:
    """Validate Command envelope; route TP-19 tutor / TP-21 content; defer rest."""
    if not isinstance(payload, Mapping):
        raise CommandRejected("command payload must be a mapping")
    command_type = payload.get("command_type")
    if not isinstance(command_type, str) or not command_type:
        raise CommandRejected("command_type is required")
    if command_type not in KNOWN_COMMAND_TYPES:
        raise CommandRejected(f"unknown command_type {command_type!r}")
    required = REQUIRED_FIELDS[command_type]
    missing = sorted(f for f in required if f not in payload)
    if missing:
        raise CommandRejected(f"missing fields for {command_type}: {missing}")

    if command_type in _DEFERRED:
        raise CommandNotImplementedError(
            f"{command_type} accepted at application boundary; "
            "business handler deferred to a later TP"
        )

    if command_type == "StartNextAction":
        try:
            return _dispatch_start_next_action(payload)
        except ValueError as exc:
            raise CommandRejected(str(exc)) from exc

    if command_type == "CreateAndActivateGoal":
        try:
            return _dispatch_create_and_activate_goal(payload)
        except ValueError as exc:
            raise CommandRejected(str(exc)) from exc

    if command_type == "SubmitNextActionAnswer":
        try:
            return _dispatch_submit_next_action_answer(payload)
        except ValueError as exc:
            raise CommandRejected(str(exc)) from exc

    if command_type == "OpenMistake":
        return _dispatch_open_mistake(payload)

    if command_type == "CaptureMistakePhoto":
        return _dispatch_capture_mistake_photo(payload)

    if command_type in _SCHOOL_COMMANDS:
        return _dispatch_school(command_type, payload)

    if command_type in _CONTENT_COMMANDS:
        return _dispatch_content(command_type, payload)

    if command_type in _SETTINGS_COMMANDS:
        return _dispatch_settings(command_type, payload)

    if command_type in _TUTOR_COMMANDS:
        return _dispatch_tutor(command_type, payload)

    if command_type in _EMOTION_COMMANDS:
        return _dispatch_emotion(command_type, payload)

    raise CommandNotImplementedError(f"unhandled command_type {command_type!r}")


def _dispatch_start_next_action(payload: Mapping[str, Any]) -> CommandResult:
    """TP-20: acknowledge StartNextAction against CCPM Next Action projection."""
    from ailos_api.twin_runtime import get_twin_runtime

    student_id = UUID(str(payload["student_id"]))
    raw_item = payload.get("plan_item_id")
    plan_item_id = None if raw_item in (None, "") else str(raw_item)
    started = get_twin_runtime().start_next_action(
        student_id=student_id, plan_item_id=plan_item_id
    )
    return CommandResult(
        status="ok",
        command_type="StartNextAction",
        detail="next_action_started",
        payload=started,
    )


def _dispatch_create_and_activate_goal(payload: Mapping[str, Any]) -> CommandResult:
    """TP-41: Draft→Active Goal then generate the first CCPM plan."""
    from ailos_api.learning_loop_runtime import get_learning_loop

    student_id = UUID(str(payload["student_id"]))
    title = payload.get("title")
    domain_ids = payload.get("domain_ids")
    created = get_learning_loop().create_and_activate_goal(
        student_id=student_id,
        title=str(title) if title else None,
        domain_ids=[str(x) for x in domain_ids] if domain_ids else None,
        success_criteria=payload.get("success_criteria"),
    )
    return CommandResult(
        status="ok",
        command_type="CreateAndActivateGoal",
        detail="goal_active",
        payload=created,
    )


def _dispatch_submit_next_action_answer(payload: Mapping[str, Any]) -> CommandResult:
    """TP-41: objective answer → committed Evidence → L4 Mastery/FSRS."""
    from ailos_api.learning_loop_runtime import get_learning_loop

    student_id = UUID(str(payload["student_id"]))
    assessment_id = UUID(str(payload["assessment_id"]))
    item_id = str(payload["item_id"])
    response = str(payload["response"])
    hint_raw = payload.get("hint_level", 0)
    hint_level = int(hint_raw) if hint_raw is not None else 0
    submitted = get_learning_loop().submit_answer(
        student_id=student_id,
        assessment_id=assessment_id,
        item_id=item_id,
        response=response,
        hint_level=hint_level,
    )
    return CommandResult(
        status="ok",
        command_type="SubmitNextActionAnswer",
        detail="answer_recorded",
        payload=submitted,
    )


def _dispatch_open_mistake(payload: Mapping[str, Any]) -> CommandResult:
    """TP-22: OpenMistake — open mistake detail; never touches Mastery."""
    from ailos_api.mistake_runtime import get_mistake_runtime

    student_id = UUID(str(payload["student_id"]))
    mistake_id = UUID(str(payload["mistake_id"]))
    opened = get_mistake_runtime().open_mistake(
        student_id=student_id, mistake_id=mistake_id
    )
    return CommandResult(
        status="ok",
        command_type="OpenMistake",
        detail="mistake_opened",
        payload=opened,
    )


def _dispatch_capture_mistake_photo(payload: Mapping[str, Any]) -> CommandResult:
    """TP-23: CaptureMistakePhoto → create Mistake + OCR (CI Stub)."""
    from ailos_api.mistake_runtime import get_mistake_runtime

    student_id = UUID(str(payload["student_id"]))
    image_ref = str(payload["image_ref"]).strip()
    subject_raw = payload.get("subject")
    subject = str(subject_raw).strip() if subject_raw else None
    try:
        captured = get_mistake_runtime().capture_mistake_photo(
            student_id=student_id,
            image_ref=image_ref,
            subject=subject or None,
        )
    except ValueError as exc:
        raise CommandRejected(str(exc)) from exc
    return CommandResult(
        status="ok",
        command_type="CaptureMistakePhoto",
        detail="mistake_photo_captured",
        payload=captured,
    )


def _parse_iso_datetime(raw: object, *, field: str) -> datetime:
    from datetime import UTC, datetime

    if not isinstance(raw, str) or not raw.strip():
        raise CommandRejected(f"{field} must be an ISO-8601 string")
    text = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise CommandRejected(f"invalid {field}: {raw!r}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


def _dispatch_school(command_type: str, payload: Mapping[str, Any]) -> CommandResult:
    """TP-23: ScheduleExam / CaptureHomework."""
    from ailos_api.school_runtime import get_school_runtime

    runtime = get_school_runtime()
    student_id = UUID(str(payload["student_id"]))
    try:
        if command_type == "ScheduleExam":
            subjects_raw = payload.get("subjects")
            if not isinstance(subjects_raw, list) or not subjects_raw:
                raise CommandRejected("subjects must be a non-empty list")
            weight = payload.get("weight")
            if not isinstance(weight, (int, float)) or isinstance(weight, bool):
                raise CommandRejected("weight must be a number")
            result = runtime.schedule_exam(
                student_id=student_id,
                exam_type=str(payload["exam_type"]),
                at=_parse_iso_datetime(payload["at"], field="at"),
                subjects=[str(s) for s in subjects_raw],
                weight=float(weight),
            )
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="exam_scheduled",
                payload=result,
            )
        if command_type == "CaptureHomework":
            refs_raw = payload.get("photo_refs")
            if not isinstance(refs_raw, list) or not refs_raw:
                raise CommandRejected("photo_refs must be a non-empty list")
            content_raw = payload.get("content_item_id")
            content_id = UUID(str(content_raw)) if content_raw else None
            parsed = bool(payload.get("parsed", False))
            source_ref = payload.get("source_ref")
            result = runtime.capture_homework(
                student_id=student_id,
                photo_refs=[str(r) for r in refs_raw],
                due_at=_parse_iso_datetime(payload["due_at"], field="due_at"),
                subject=str(payload["subject"]),
                content_item_id=content_id,
                parsed=parsed,
                source_ref=str(source_ref) if source_ref else None,
            )
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="homework_captured",
                payload=result,
            )
    except ValueError as exc:
        raise CommandRejected(str(exc)) from exc
    raise CommandRejected(f"unhandled school command {command_type}")


def _dispatch_emotion(
    command_type: str, payload: Mapping[str, Any]
) -> CommandResult:
    from ailos_domain.emotion import EmotionProposalRejected

    from ailos_api.emotion_runtime import get_emotion_service

    svc = get_emotion_service()
    student_id = UUID(str(payload["student_id"]))
    signals_or_ids = payload.get("behavior_event_ids")
    if not isinstance(signals_or_ids, list):
        raise CommandRejected("behavior_event_ids must be a list")
    evidence = [str(x) for x in signals_or_ids]

    try:
        if command_type == "ApplyEmotionBehavior":
            raw_signals = payload.get("signals")
            if not isinstance(raw_signals, list):
                raise CommandRejected("signals must be a list")
            result = svc.apply_behavior(
                student_id,
                signals=[str(s) for s in raw_signals],
                behavior_event_ids=evidence,
            )
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="emotion_behavior_applied",
                payload={
                    "emotion_state": result.state.to_dict(),
                    "load_reduction": result.load_reduction.to_dict(),
                    "event_id": str(result.event.event_id),
                },
            )

        if command_type == "CommitEmotionProposal":
            proposal = payload.get("proposal")
            if not isinstance(proposal, Mapping):
                raise CommandRejected("proposal must be a mapping")
            result = svc.hybrid_commit(
                student_id,
                proposal=dict(proposal),
                behavior_event_ids=evidence,
            )
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="emotion_hybrid_commit",
                payload={
                    "emotion_state": result.state.to_dict(),
                    "load_reduction": result.load_reduction.to_dict(),
                    "event_id": str(result.event.event_id),
                },
            )
    except EmotionProposalRejected as exc:
        return CommandResult(
            status="rejected",
            command_type=command_type,
            detail=str(exc),
            payload={"emotion_state": svc.get_or_init(student_id).to_dict()},
        )

    raise CommandNotImplementedError(f"unhandled emotion command {command_type!r}")


def _dispatch_content(
    command_type: str, payload: Mapping[str, Any]
) -> CommandResult:
    from ailos_api.content_runtime import get_content_engine

    engine = get_content_engine()

    if command_type == "AddSiteSource":
        src = engine.add_site_source(
            name=str(payload["name"]),
            base_url=str(payload["base_url"]),
            enabled=bool(payload.get("enabled", True)),
            notes=(
                str(payload["notes"]) if payload.get("notes") is not None else None
            ),
            smart_extract=bool(payload.get("smart_extract", False)),
        )
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="site_source_added",
            payload=src.to_dict(),
        )

    if command_type == "RemoveSiteSource":
        sid = UUID(str(payload["site_source_id"]))
        engine.remove_site_source(sid)
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="site_source_removed",
            payload={"site_source_id": str(sid)},
        )

    if command_type == "UpdateSiteSourceSmartExtract":
        sid = UUID(str(payload["site_source_id"]))
        try:
            src = engine.set_site_smart_extract(
                sid, smart_extract=bool(payload["smart_extract"])
            )
        except SiteSourceError as exc:
            raise CommandRejected(str(exc)) from exc
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="site_source_smart_extract_updated",
            payload=src.to_dict(),
        )

    if command_type == "RunSmartExtract":
        from ailos_api.smart_extract_runtime import run_smart_extract

        sid = UUID(str(payload["site_source_id"]))
        profile_id = (
            str(payload["profile_id"])
            if payload.get("profile_id") is not None
            else None
        )
        summary = run_smart_extract(site_source_id=sid, profile_id=profile_id)
        return CommandResult(
            status="ok" if summary.get("status") == "ok" else "error",
            command_type=command_type,
            detail=str(
                summary.get("abandon_reason")
                or summary.get("detail")
                or summary.get("status")
                or "smart_extract"
            ),
            payload=summary,
        )

    if command_type == "IngestContentPaste":
        layer_raw = str(payload.get("source_layer") or "internet")
        try:
            layer = SourceLayer(layer_raw)
        except ValueError as exc:
            raise CommandRejected(f"invalid source_layer {layer_raw!r}") from exc
        item = engine.ingest_paste(
            text=str(payload["text"]),
            source_url=(
                str(payload["source_url"])
                if payload.get("source_url") is not None
                else None
            ),
            source_layer=layer,
        )
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="ingested",
            payload=item.to_dict(),
        )

    if command_type == "UpdateCrawlPolicy":
        from ailos_api.settings_persist import SettingsPersistError
        from ailos_api.settings_runtime import get_settings_runtime

        try:
            applied = get_settings_runtime().update_crawl_settings(dict(payload))
        except SettingsPersistError as exc:
            return CommandResult(
                status="error",
                command_type=command_type,
                detail=str(exc),
                payload={"ok": False, "error": str(exc)},
            )
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="crawl_policy_updated",
            payload=applied,
        )

    if command_type == "DiscoverSiteSources":
        limit = int(payload.get("limit", 10))
        try:
            hits = engine.discover_site_sources(str(payload["query"]), limit=limit)
        except Exception as exc:  # noqa: BLE001 — never bubble as HTTP 500
            from ailos_api.crawl_loop import note_console_error
            from ailos_api.network_errors import (
                classify_network_error,
                network_error_payload,
            )

            detail, message = classify_network_error(exc, kind="search")
            note_console_error(detail, message)
            return CommandResult(
                status="error",
                command_type=command_type,
                detail=detail,
                payload=network_error_payload(
                    detail=detail,
                    message=message,
                    extra={
                        "candidates": [],
                        "provider": getattr(
                            engine.discovery.provider, "provider_id", "unknown"
                        ),
                        "site_source_count": len(engine.list_site_sources()),
                    },
                ),
            )
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="discovered",
            payload={
                "candidates": [c.to_dict() for c in hits],
                "provider": getattr(
                    engine.discovery.provider, "provider_id", "unknown"
                ),
                "site_source_count": len(engine.list_site_sources()),
            },
        )

    if command_type == "ConfirmDiscoveredSiteSource":
        sid = UUID(str(payload["discovery_id"]))
        try:
            src = engine.confirm_discovered_site_source(
                sid,
                enabled=bool(payload.get("enabled", True)),
                notes=(
                    str(payload["notes"])
                    if payload.get("notes") is not None
                    else None
                ),
            )
        except SiteSourceError as exc:
            raise CommandRejected(str(exc)) from exc
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="site_source_confirmed",
            payload=src.to_dict(),
        )

    if command_type == "SetCrawlSchedulerEnabled":
        from ailos_api.crawl_loop import set_crawl_loop_enabled

        state = set_crawl_loop_enabled(bool(payload["enabled"]))
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="crawl_scheduler_updated",
            payload=state.to_dict(),
        )

    if command_type == "TriggerCrawlOnce":
        from ailos_api.crawl_loop import run_manual_crawl_once_sync

        summary = run_manual_crawl_once_sync()
        detail = "crawl_once_triggered"
        if summary.get("status") == "error":
            errs = summary.get("errors") or []
            if errs and isinstance(errs[0], Mapping):
                detail = str(errs[0].get("detail") or "fetch_error")
            else:
                detail = "fetch_error"
        return CommandResult(
            status="ok" if summary.get("status") != "error" else "error",
            command_type=command_type,
            detail=detail,
            payload=summary,
        )

    raise CommandNotImplementedError(f"unhandled content command {command_type!r}")


def _dispatch_settings(
    command_type: str, payload: Mapping[str, Any]
) -> CommandResult:
    from ailos_api.settings_persist import SettingsPersistError
    from ailos_api.settings_runtime import get_settings_runtime

    runtime = get_settings_runtime()

    try:
        if command_type == "UpdateModelRoute":
            try:
                updated = runtime.update_model_route(dict(payload))
            except ValueError as exc:
                return CommandResult(
                    status="error",
                    command_type=command_type,
                    detail=str(exc),
                    payload={"ok": False},
                )
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="model_route_updated",
                payload=updated,
            )

        if command_type == "UpsertModelProfile":
            updated = runtime.upsert_model_profile(dict(payload))
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="model_profile_upserted",
                payload=updated,
            )

        if command_type == "DeleteModelProfile":
            try:
                deleted = runtime.delete_model_profile(dict(payload))
            except ValueError as exc:
                return CommandResult(
                    status="error",
                    command_type=command_type,
                    detail=str(exc),
                    payload={"profile_id": payload.get("profile_id")},
                )
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="model_profile_deleted",
                payload=deleted,
            )

        if command_type == "TestModelProfile":
            result = runtime.test_model_profile(dict(payload))
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="model_profile_tested",
                payload=result,
            )

        if command_type == "ListProviderModels":
            result = runtime.list_provider_models(dict(payload))
            return CommandResult(
                status="ok" if result.get("ok", True) else "error",
                command_type=command_type,
                detail=str(result.get("detail", "provider_models_listed")),
                payload=result,
            )

        if command_type == "TestModelRoute":
            result = runtime.test_model_route(dict(payload))
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="model_route_tested",
                payload=result,
            )

        if command_type == "UpdatePlanningPolicy":
            updated = runtime.update_planning_policy(dict(payload))
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="planning_policy_updated",
                payload=updated,
            )

        if command_type == "UpdateStudentProfile":
            from ailos_domain.subjects import StudentProfileValidationError

            try:
                updated = runtime.update_student_profile(dict(payload))
            except StudentProfileValidationError as exc:
                return CommandResult(
                    status="error",
                    command_type=command_type,
                    detail=str(exc),
                    payload={
                        "ok": False,
                        "field": exc.field,
                        "illegal_values": list(exc.illegal_values),
                    },
                )
            return CommandResult(
                status="ok",
                command_type=command_type,
                detail="student_profile_updated",
                payload=updated,
            )
    except SettingsPersistError as exc:
        return CommandResult(
            status="error",
            command_type=command_type,
            detail=str(exc),
            payload={"ok": False, "error": str(exc)},
        )

    raise CommandNotImplementedError(f"unhandled settings command {command_type!r}")


def _dispatch_tutor(command_type: str, payload: Mapping[str, Any]) -> CommandResult:
    from ailos_api.tutor_runtime import get_tutor_runtime

    runtime = get_tutor_runtime()
    student_id = UUID(str(payload["student_id"]))

    if command_type == "SendCompanionMessage":
        reply = runtime.companion.reply(
            student_id=student_id,
            text=str(payload["text"]),
        )
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="companion_reply",
            payload=reply.to_dict(),
        )

    if command_type == "RequestTeaching":
        kps = payload["knowledge_point_ids"]
        if not isinstance(kps, list):
            raise CommandRejected("knowledge_point_ids must be a list")
        taught = runtime.teacher.teach_text(
            student_id=student_id,
            knowledge_point_ids=[str(k) for k in kps],
            topic=str(payload["topic"]),
            twin_summary=(
                dict(payload["twin_summary"])
                if isinstance(payload.get("twin_summary"), Mapping)
                else None
            ),
        )
        return CommandResult(
            status="ok" if not taught.rejected else "rejected",
            command_type=command_type,
            detail="teach_text",
            payload=taught.to_dict(),
        )

    if command_type == "RequestImageTeaching":
        kps_raw = payload.get("knowledge_point_ids") or []
        if kps_raw and not isinstance(kps_raw, list):
            raise CommandRejected("knowledge_point_ids must be a list")
        taught = runtime.teacher.teach_from_image(
            student_id=student_id,
            image_ref=str(payload["image_ref"]),
            knowledge_point_ids=[str(k) for k in kps_raw] if kps_raw else None,
        )
        return CommandResult(
            status="ok" if not taught.rejected else "rejected",
            command_type=command_type,
            detail="teach_from_image",
            payload=taught.to_dict(),
        )

    if command_type == "RequestExamItem":
        kps = payload["knowledge_point_ids"]
        if not isinstance(kps, list):
            raise CommandRejected("knowledge_point_ids must be a list")
        competency = str(payload.get("competency") or "apply")
        exam = runtime.examiner.select_or_draft(
            student_id=student_id,
            knowledge_point_ids=[str(k) for k in kps],
            competency=competency,
            difficulty=(
                str(payload["difficulty"]) if payload.get("difficulty") else None
            ),
        )
        return CommandResult(
            status="ok" if not exam.rejected else "rejected",
            command_type=command_type,
            detail=exam.source,
            payload=exam.to_dict(),
        )

    raise CommandNotImplementedError(f"unhandled tutor command {command_type!r}")
