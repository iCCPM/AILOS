"""In-memory Content Engine runtime for API (TP-21/26).

Runtime default: httpx fetcher + live crawl_policy throttle.
CI / tests: ``AILOS_CONTENT_FETCHER=stub`` (StubFetcher / recorded fixtures).
"""

from __future__ import annotations

import os

from ailos_domain.content import (
    ContentEngine,
    CrawlPolicy,
    StubSiteSearchProvider,
    default_crawl_policy,
    default_idle_windows,
    load_recorded_fetcher,
)
from ailos_domain.events import InMemoryEventStore
from ailos_domain.knowledge import load_sz_junior_math_graph

_engine: ContentEngine | None = None


def _fetcher_mode() -> str:
    """``stub`` for CI; ``httpx`` is the runtime default."""
    raw = os.environ.get("AILOS_CONTENT_FETCHER", "").strip().lower()
    if raw in {"stub", "recorded", "fixture"}:
        return "stub"
    if raw in {"httpx", "live"}:
        return "httpx"
    # Pytest always stays offline unless explicitly overridden to httpx.
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return "stub"
    return "httpx"


def _build_engine() -> ContentEngine:
    mode = _fetcher_mode()
    if mode == "stub":
        return ContentEngine(
            graph=load_sz_junior_math_graph(),
            event_store=InMemoryEventStore(),
            fetcher=load_recorded_fetcher(),
            policy=default_crawl_policy(),
            idle_windows=default_idle_windows(),
            search_provider=StubSiteSearchProvider(),
            live_throttle=False,
        )
    from ailos_api.http_fetcher import HttpxContentFetcher

    return ContentEngine(
        graph=load_sz_junior_math_graph(),
        event_store=InMemoryEventStore(),
        fetcher=HttpxContentFetcher(),
        policy=default_crawl_policy(),
        idle_windows=default_idle_windows(),
        search_provider=StubSiteSearchProvider(),
        live_throttle=True,
    )


def get_content_engine() -> ContentEngine:
    global _engine
    if _engine is None:
        _engine = _build_engine()
    return _engine


def reset_content_engine() -> None:
    global _engine
    _engine = None


def apply_crawl_policy(policy: CrawlPolicy) -> CrawlPolicy:
    engine = get_content_engine()
    engine.set_crawl_policy(policy)
    return engine.policy
