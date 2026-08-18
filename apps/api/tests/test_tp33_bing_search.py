"""TP-33: Bing HTML search + discover/fetch network resilience (offline)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
import pytest
from ailos_domain.content import StubSiteSearchProvider
from ailos_domain.content.discovery import DiscoveredSiteCandidate
from fastapi.testclient import TestClient

from ailos_api.bing_html_search_provider import (
    BingHtmlSearchProvider,
    parse_bing_html,
)
from ailos_api.content_runtime import reset_content_engine, search_mode
from ailos_api.crawl_loop import get_crawl_loop_state, reset_crawl_loop_state
from ailos_api.http_app import create_app
from ailos_api.http_fetcher import ContentFetchError, HttpxContentFetcher

BING_SERP_HTML = """
<!DOCTYPE html>
<html><body>
<ol id="b_results">
  <li class="b_algo">
    <div class="b_tpcn">
      <a class="tilk" href="https://www.example.com/icon">icon</a>
    </div>
    <h2><a href="https://www.example.com/math/">Junior Math Exercises</a></h2>
    <div class="b_caption"><p class="b_lineclamp2">Practice quadratic
    equations for zhongkao.</p></div>
  </li>
  <li class="b_algo">
    <h2><a href="https://fixtures.ailos.local/quiz/">Fixture Quiz Bank</a></h2>
    <div class="b_caption"><p>Recorded offline candidate.</p></div>
  </li>
</ol>
</body></html>
"""


@pytest.fixture(autouse=True)
def _stub_modes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILOS_CONTENT_FETCHER", "stub")
    monkeypatch.setenv("AILOS_CONTENT_SEARCH", "stub")
    monkeypatch.setenv("AILOS_CRAWL_LOOP", "0")
    monkeypatch.setenv("AILOS_EVENT_STORE", "memory")
    reset_content_engine()
    reset_crawl_loop_state()
    yield
    reset_content_engine()
    reset_crawl_loop_state()


def test_bing_html_parser_output_matches_stub_shape() -> None:
    parsed = parse_bing_html(BING_SERP_HTML)
    assert len(parsed) >= 2
    title, url, snippet = parsed[0]
    hit = DiscoveredSiteCandidate(
        id=uuid4(),
        name=title,
        base_url="https://www.example.com/",
        snippet=snippet,
        discovered_at=datetime(2026, 8, 17, 0, 0, tzinfo=UTC),
    )
    stub = StubSiteSearchProvider().search("x", limit=1)[0]
    assert set(hit.to_dict().keys()) == set(stub.to_dict().keys())
    assert url.startswith("https://www.example.com")
    assert snippet and "quadratic" in snippet


def test_bing_provider_uses_mock_transport_no_network() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "cn.bing.com" in str(request.url)
        assert request.url.params.get("q") == "中考数学"
        return httpx.Response(200, text=BING_SERP_HTML)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport, follow_redirects=True)
    provider = BingHtmlSearchProvider(_client=client)
    hits = provider.search("中考数学", limit=5)
    assert len(hits) >= 1
    stub = StubSiteSearchProvider().search("x", limit=1)[0]
    assert set(hits[0].to_dict().keys()) == set(stub.to_dict().keys())
    assert provider.provider_id == "bing_html"
    provider.close()


def test_search_mode_defaults_and_aliases(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AILOS_CONTENT_SEARCH", raising=False)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("CI", raising=False)
    assert search_mode() == "bing_html"
    monkeypatch.setenv("AILOS_CONTENT_SEARCH", "bing")
    assert search_mode() == "bing_html"
    monkeypatch.setenv("AILOS_CONTENT_SEARCH", "ddg")
    assert search_mode() == "duckduckgo_html"
    monkeypatch.setenv("AILOS_CONTENT_SEARCH", "stub")
    assert search_mode() == "stub"


def test_discover_connect_error_returns_structured_command_not_500(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failing = MagicMock()
    failing.provider_id = "bing_html"
    failing.search.side_effect = httpx.ConnectError("Connection refused")

    class _Buf:
        provider = failing

        def discover(self, query: str, *, limit: int = 10):
            return failing.search(query, limit=limit)

    engine = MagicMock()
    engine.discovery = _Buf()
    engine.discover_site_sources.side_effect = lambda q, limit=10: failing.search(
        q, limit=limit
    )
    engine.list_site_sources.return_value = []
    monkeypatch.setattr("ailos_api.content_runtime.get_content_engine", lambda: engine)

    client = TestClient(create_app())
    res = client.post(
        "/commands",
        json={"command_type": "DiscoverSiteSources", "query": "中考数学", "limit": 3},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "error"
    assert body["detail"] == "search_network_error"
    assert body["payload"]["ok"] is False
    assert body["payload"]["candidates"] == []
    state = get_crawl_loop_state()
    assert state.last_status == "error"
    assert state.last_error is not None
    assert "search_network_error" in state.last_error


def test_fetcher_non_2xx_classified_detail() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="forbidden")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = HttpxContentFetcher(client=client, respect_robots=False)
    with pytest.raises(ContentFetchError) as excinfo:
        fetcher.fetch("https://example.com/blocked")
    assert excinfo.value.detail == "fetch_http_403"
    assert "fetch_http_403" in str(excinfo.value)
