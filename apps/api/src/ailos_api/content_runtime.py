"""In-memory Content Engine runtime for API (TP-21). Offline stub fetcher only."""

from __future__ import annotations

from ailos_domain.content import (
    ContentEngine,
    CrawlPolicy,
    default_crawl_policy,
    default_idle_windows,
    load_recorded_fetcher,
)
from ailos_domain.events import InMemoryEventStore
from ailos_domain.knowledge import load_sz_junior_math_graph

_engine: ContentEngine | None = None


def get_content_engine() -> ContentEngine:
    global _engine
    if _engine is None:
        _engine = ContentEngine(
            graph=load_sz_junior_math_graph(),
            event_store=InMemoryEventStore(),
            fetcher=load_recorded_fetcher(),
            policy=default_crawl_policy(),
            idle_windows=default_idle_windows(),
        )
    return _engine


def reset_content_engine() -> None:
    global _engine
    _engine = None


def apply_crawl_policy(policy: CrawlPolicy) -> CrawlPolicy:
    engine = get_content_engine()
    engine.set_crawl_policy(policy)
    return engine.policy
