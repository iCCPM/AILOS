"""Content progress aggregates — content_item + crawl_fetch_log (TP-26).

Field names match DATABASE_SCHEMA §4 / §4b; no invented column aliases.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

from ailos_domain.content.models import ContentItem, ContentItemStore
from ailos_domain.content.registry import SiteSourceRegistry
from ailos_domain.content.scheduler import CrawlFetchLogEntry


def _item_kind(item: ContentItem) -> str:
    """题型 from parsed.spec.kind after Parsing; unknown if not parsed."""
    if item.parsed is None:
        return "unknown"
    kind = item.parsed.spec.get("kind")
    if isinstance(kind, str) and kind.strip():
        return kind
    return "unknown"


def build_content_progress(
    *,
    registry: SiteSourceRegistry,
    store: ContentItemStore,
    fetch_log: Sequence[CrawlFetchLogEntry],
    recent_n: int = 20,
) -> dict[str, Any]:
    """Aggregate progress for ContentProgressQuery."""
    items = store.all_items()
    by_status: Counter[str] = Counter()
    by_kind: Counter[str] = Counter()
    by_subject: Counter[str] = Counter()
    for item in items:
        by_status[item.pipeline_status.value] += 1
        by_kind[_item_kind(item)] += 1
        by_subject[item.subject] += 1

    logs = sorted(fetch_log, key=lambda e: e.started_at, reverse=True)
    if recent_n > 0:
        logs = logs[:recent_n]

    return {
        "site_source_count": len(registry.list_all()),
        "item_count": len(items),
        "by_pipeline_status": dict(sorted(by_status.items())),
        "by_item_kind": dict(sorted(by_kind.items())),
        "by_subject": dict(sorted(by_subject.items())),
        "recent_fetch_logs": [e.to_dict() for e in logs],
    }
