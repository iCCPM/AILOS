"""Command dispatch — Interface envelopes → tutor / content / emotion handlers.

Known ``command_type`` values align with ``packages/contracts`` commands.ts.
Teacher / Examiner / Companion never write Mastery / Evidence.
Content commands never auto-publish AI drafts.
Emotion commands never allow AI to UPDATE dims without behavior evidence.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from ailos_domain.content import CrawlPolicy, SiteSourceError, SourceLayer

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
        "UpdateCrawlPolicy",
        "DiscoverSiteSources",
        "ConfirmDiscoveredSiteSource",
        "ApplyEmotionBehavior",
        "CommitEmotionProposal",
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
    "UpdateCrawlPolicy": frozenset({"command_type"}),
    "DiscoverSiteSources": frozenset({"command_type", "query"}),
    "ConfirmDiscoveredSiteSource": frozenset({"command_type", "discovery_id"}),
    "ApplyEmotionBehavior": frozenset(
        {"command_type", "student_id", "signals", "behavior_event_ids"}
    ),
    "CommitEmotionProposal": frozenset(
        {"command_type", "student_id", "proposal", "behavior_event_ids"}
    ),
}

_DEFERRED = frozenset()
_CONTENT_COMMANDS = frozenset(
    {
        "AddSiteSource",
        "RemoveSiteSource",
        "IngestContentPaste",
        "UpdateCrawlPolicy",
        "DiscoverSiteSources",
        "ConfirmDiscoveredSiteSource",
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
        return _dispatch_start_next_action(payload)

    if command_type == "OpenMistake":
        return _dispatch_open_mistake(payload)

    if command_type in _CONTENT_COMMANDS:
        return _dispatch_content(command_type, payload)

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
    from ailos_api.content_runtime import apply_crawl_policy, get_content_engine

    engine = get_content_engine()

    if command_type == "AddSiteSource":
        src = engine.add_site_source(
            name=str(payload["name"]),
            base_url=str(payload["base_url"]),
            enabled=bool(payload.get("enabled", True)),
            notes=(
                str(payload["notes"]) if payload.get("notes") is not None else None
            ),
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
        current = engine.policy
        policy = CrawlPolicy(
            max_concurrent=int(
                payload.get("max_concurrent", current.max_concurrent)
            ),
            request_interval_seconds=float(
                payload.get(
                    "request_interval_seconds", current.request_interval_seconds
                )
            ),
            max_urls_per_run=int(
                payload.get("max_urls_per_run", current.max_urls_per_run)
            ),
            enabled=bool(payload.get("enabled", current.enabled)),
        )
        applied = apply_crawl_policy(policy)
        return CommandResult(
            status="ok",
            command_type=command_type,
            detail="crawl_policy_updated",
            payload=applied.to_dict(),
        )

    if command_type == "DiscoverSiteSources":
        limit = int(payload.get("limit", 10))
        hits = engine.discover_site_sources(str(payload["query"]), limit=limit)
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

    raise CommandNotImplementedError(f"unhandled content command {command_type!r}")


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
