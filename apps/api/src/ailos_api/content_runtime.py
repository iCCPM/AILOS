"""In-memory Content Engine runtime for API (TP-21/26/27/33).

Runtime default: httpx fetcher + Bing HTML search + live throttle.
CI / tests: ``AILOS_CONTENT_FETCHER=stub`` / ``AILOS_CONTENT_SEARCH=stub``.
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
from ailos_domain.knowledge import load_sz_junior_math_graph

from ailos_api.crawl_persist import upsert_fetch_logs, upsert_site_source
from ailos_api.event_store import get_event_store

_engine: ContentEngine | None = None


def fetcher_mode() -> str:
    """``stub`` for CI; ``httpx`` is the runtime default."""
    raw = os.environ.get("AILOS_CONTENT_FETCHER", "").strip().lower()
    if raw in {"stub", "recorded", "fixture"}:
        return "stub"
    if raw in {"httpx", "live"}:
        return "httpx"
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return "stub"
    return "httpx"


def _fetcher_mode() -> str:
    return fetcher_mode()


def search_mode() -> str:
    """Runtime default ``bing_html``; CI/pytest → ``stub``.

    ``AILOS_CONTENT_SEARCH`` values:
    - stub / recorded / fixture → stub
    - bing / bing_html → bing_html (default)
    - ddg / duckduckgo / duckduckgo_html → duckduckgo_html
    """
    raw = os.environ.get("AILOS_CONTENT_SEARCH", "").strip().lower()
    if raw in {"stub", "recorded", "fixture"}:
        return "stub"
    if raw in {"bing", "bing_html"}:
        return "bing_html"
    if raw in {"duckduckgo", "duckduckgo_html", "ddg"}:
        return "duckduckgo_html"
    # Legacy alias: live previously meant DDG; TP-33 maps live → bing.
    if raw == "live":
        return "bing_html"
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return "stub"
    if os.environ.get("CI"):
        return "stub"
    return "bing_html"


def _search_mode() -> str:
    return search_mode()


def _search_provider():
    mode = _search_mode()
    if mode == "stub":
        return StubSiteSearchProvider()
    if mode == "duckduckgo_html":
        from ailos_api.html_search_provider import DuckDuckGoHtmlSearchProvider

        return DuckDuckGoHtmlSearchProvider()
    from ailos_api.bing_html_search_provider import BingHtmlSearchProvider

    return BingHtmlSearchProvider()


def _build_engine() -> ContentEngine:
    mode = _fetcher_mode()
    common = dict(
        graph=load_sz_junior_math_graph(),
        event_store=get_event_store(),
        policy=default_crawl_policy(),
        idle_windows=default_idle_windows(),
        search_provider=_search_provider(),
        on_site_source_changed=upsert_site_source,
        on_fetch_logs_changed=upsert_fetch_logs,
    )
    if mode == "stub":
        engine = ContentEngine(
            **common,
            fetcher=load_recorded_fetcher(),
            live_throttle=False,
        )
    else:
        from ailos_api.http_fetcher import HttpxContentFetcher

        engine = ContentEngine(
            **common,
            fetcher=HttpxContentFetcher(),
            live_throttle=True,
        )
    _publish_owner_approved_banks(engine)
    from ailos_api.content_persist import hydrate_published_into_store

    hydrate_published_into_store(engine.store)
    return engine


def _publish_owner_approved_banks(engine: ContentEngine) -> None:
    """Publish owner-approved ALG-QUAD draft bank (not TP-42 alg_chain).

    TP-42 alg_chain_draft_bank is explicit CLI only — never called here.
    幂等：PG 已发布指纹跳过，重启不重复产生 ContentPublished 事件。
    """
    import logging

    from ailos_domain.content.alg_quad_draft_bank import publish_alg_quad_draft_bank

    from ailos_api.content_persist import load_published_fingerprints

    log = logging.getLogger(__name__)
    try:
        stats = publish_alg_quad_draft_bank(
            engine.pipeline, skip_fingerprints=load_published_fingerprints()
        )
        if stats["published"]:
            log.info("owner-approved bank published: %s", stats)
    except Exception:
        log.exception("owner-approved bank publish failed")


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
