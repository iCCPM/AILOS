"""Persist crawl_fetch_log / site_source to Postgres when DSN is set (TP-27)."""

from __future__ import annotations

from collections.abc import Sequence

import psycopg
from ailos_domain.content.registry import SiteSource, SiteSourceRegistry
from ailos_domain.content.scheduler import CrawlFetchLogEntry

from ailos_api.event_store import database_url


def upsert_site_source(src: SiteSource) -> None:
    dsn = database_url()
    if not dsn:
        return
    with psycopg.connect(dsn) as conn:
        conn.execute(
            """
            INSERT INTO site_source (id, name, base_url, enabled, notes, created_at, smart_extract)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                base_url = EXCLUDED.base_url,
                enabled = EXCLUDED.enabled,
                notes = EXCLUDED.notes,
                smart_extract = EXCLUDED.smart_extract
            """,
            (
                src.id,
                src.name,
                src.base_url,
                src.enabled,
                src.notes,
                src.created_at,
                bool(getattr(src, "smart_extract", False)),
            ),
        )
        conn.commit()


def load_site_sources_into(registry: SiteSourceRegistry) -> int:
    """Overlay site_source rows onto registry. Returns count loaded; 0 on miss/fail."""
    import logging
    from datetime import UTC

    log = logging.getLogger(__name__)
    dsn = database_url()
    if not dsn:
        return 0
    try:
        with psycopg.connect(dsn) as conn:
            try:
                rows = conn.execute(
                    """
                    SELECT id, name, base_url, enabled, notes, created_at, smart_extract
                    FROM site_source
                    ORDER BY created_at
                    """
                ).fetchall()
            except Exception:
                rows = conn.execute(
                    """
                    SELECT id, name, base_url, enabled, notes, created_at
                    FROM site_source
                    ORDER BY created_at
                    """
                ).fetchall()
                rows = [(*r, False) for r in rows]
    except Exception as exc:
        log.error("load_site_sources_into failed: %s", type(exc).__name__)
        return 0

    loaded = 0
    for row in rows:
        sid, name, base_url, enabled, notes, created_at, smart_extract = row
        created = created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        src = SiteSource(
            id=sid if hasattr(sid, "hex") else __import__("uuid").UUID(str(sid)),
            name=str(name),
            base_url=str(base_url),
            enabled=bool(enabled),
            created_at=created,
            notes=notes,
            smart_extract=bool(smart_extract),
        )
        registry._by_id[src.id] = src
        loaded += 1
    return loaded


def upsert_fetch_logs(entries: Sequence[CrawlFetchLogEntry]) -> int:
    """Upsert crawl_fetch_log rows (including content_item_id backfill)."""
    dsn = database_url()
    if not dsn or not entries:
        return 0
    written = 0
    with psycopg.connect(dsn) as conn:
        for entry in entries:
            conn.execute(
                """
                INSERT INTO crawl_fetch_log (
                    id, site_source_id, url, started_at, finished_at,
                    status, detail, content_item_id, trigger_source
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    status = EXCLUDED.status,
                    detail = EXCLUDED.detail,
                    finished_at = EXCLUDED.finished_at,
                    content_item_id = COALESCE(
                        EXCLUDED.content_item_id, crawl_fetch_log.content_item_id
                    ),
                    trigger_source = EXCLUDED.trigger_source
                """,
                (
                    entry.id,
                    entry.site_source_id,
                    entry.url,
                    entry.started_at,
                    entry.finished_at,
                    entry.status,
                    entry.detail,
                    entry.content_item_id,
                    getattr(entry, "trigger_source", None) or "auto",
                ),
            )
            written += 1
        conn.commit()
    return written
