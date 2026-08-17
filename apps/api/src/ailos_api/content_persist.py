"""Load published content fingerprints from Postgres (restart idempotency).

Owner-approved content banks are published at engine build time; on restart the
in-memory store is empty, so the publisher needs the PG projection's fingerprint
set to skip already-published drafts and avoid duplicate ContentPublished events.
"""

from __future__ import annotations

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
