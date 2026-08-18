"""Load published content fingerprints / projections from Postgres.

CLI publish (TP-42/44) writes ContentPublished → content_item/question.
API startup hydrates those rows into the in-memory Selector store.
Never auto-publishes alg_chain_draft_bank.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ailos_domain.content.models import (
    ContentItem,
    ContentItemStore,
    ParsedPayload,
    PipelineStatus,
    QuestionProjection,
    SourceLayer,
)

from ailos_api.event_store import database_url


def load_published_fingerprints() -> frozenset[str]:
    """Fingerprints of content_item rows already published; empty on miss/fail."""
    import logging

    log = logging.getLogger(__name__)
    dsn = database_url()
    if not dsn:
        return frozenset()
    try:
        import psycopg

        with psycopg.connect(dsn) as conn:
            rows = conn.execute(
                "SELECT fingerprint FROM content_item "
                "WHERE pipeline_status = 'published'"
            ).fetchall()
    except Exception as exc:
        log.error("load_published_fingerprints failed: %s", type(exc).__name__)
        return frozenset()
    return frozenset(str(r[0]) for r in rows if r and r[0])


def _as_uuid(value: object) -> UUID:
    return value if isinstance(value, UUID) else UUID(str(value))


def _as_dt(value: object) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    text = str(value).replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def hydrate_published_into_store(store: ContentItemStore) -> int:
    """Load published content_item + question rows into the runtime Selector store."""
    import logging

    log = logging.getLogger(__name__)
    dsn = database_url()
    if not dsn:
        return 0
    try:
        import psycopg

        with psycopg.connect(dsn) as conn:
            rows = conn.execute(
                """
                SELECT
                    c.id, c.source_layer, c.source_url, c.collected_at,
                    c.pipeline_status, c.fingerprint, c.l2_id, c.l4_id,
                    c.incomplete_tag, c.subject, c.difficulty_est,
                    c.quality_reviewer, c.created_at,
                    q.id, q.stem, q.spec, q.competency,
                    q.knowledge_point_ids, q.skill_ids, q.status
                FROM content_item c
                JOIN question q ON q.content_item_id = c.id
                WHERE c.pipeline_status = 'published'
                  AND q.status = 'published'
                """
            ).fetchall()
    except Exception as exc:
        log.error("hydrate_published_into_store failed: %s", type(exc).__name__)
        return 0
    added = 0
    for row in rows:
        item_id = _as_uuid(row[0])
        if store.get(item_id) is not None:
            continue
        spec: dict[str, Any] = dict(row[15] or {})
        stem = str(row[14] or "")
        explanation = (
            str(spec["explanation"]) if spec.get("explanation") is not None else None
        )
        answer = str(spec["answer"]) if spec.get("answer") is not None else None
        item = ContentItem(
            id=item_id,
            source_layer=SourceLayer(str(row[1] or "ai")),
            source_url=row[2],
            collected_at=_as_dt(row[3]) if row[3] else None,
            pipeline_status=PipelineStatus.PUBLISHED,
            fingerprint=str(row[5]),
            l2_id=row[6],
            l4_id=row[7],
            incomplete_tag=bool(row[8]),
            subject=str(row[9]),
            difficulty_est=float(row[10]) if row[10] is not None else None,
            quality_reviewer=row[11],
            quality_reviewed=True,
            created_at=_as_dt(row[12]),
            competency=str(row[16] or "apply"),
            skill_ids=tuple(str(s) for s in (row[18] or ())),
            parsed=ParsedPayload(
                stem=stem,
                spec=spec,
                answer=answer,
                explanation=explanation,
            ),
        )
        question = QuestionProjection(
            id=_as_uuid(row[13]),
            content_item_id=item_id,
            stem=stem,
            spec=spec,
            competency=str(row[16] or "apply"),
            knowledge_point_ids=tuple(str(k) for k in (row[17] or ())),
            skill_ids=tuple(str(s) for s in (row[18] or ())),
            status="published",
        )
        store.register_published(item, question)
        added += 1
    return added
