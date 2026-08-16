"""Bing HTML search provider — cn.bing.com, no API key (TP-33).

CI must force StubSiteSearchProvider via ``AILOS_CONTENT_SEARCH=stub``.
Parses Bing SERP with stdlib HTMLParser only; output shape matches
StubSiteSearchProvider / DuckDuckGoHtmlSearchProvider.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import httpx
from ailos_domain.content.discovery import DiscoveredSiteCandidate

# Same politeness knobs as DuckDuckGoHtmlSearchProvider (UA + timeout; no extra deps).
_DEFAULT_ENDPOINT = "https://cn.bing.com/search"
_DEFAULT_UA = "AILOS-ContentBot/0.1 (+local; polite crawl)"
_DEFAULT_TIMEOUT = 15.0

_VOID = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)


class _BingResultParser(HTMLParser):
    """Collect title + URL + snippet from Bing ``li.b_algo`` result blocks."""

    def __init__(self) -> None:
        super().__init__()
        self.hits: list[tuple[str, str, str | None]] = []
        self._algo_depth = 0
        self._caption_depth = 0
        self._in_h2 = False
        self._in_title_link = False
        self._current_href: str | None = None
        self._title_parts: list[str] = []
        self._snippet_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_d = {k.lower(): v for k, v in attrs}
        classes = (attrs_d.get("class") or "").split()
        if tag == "li" and "b_algo" in classes and self._algo_depth == 0:
            self._algo_depth = 1
            self._caption_depth = 0
            self._current_href = None
            self._title_parts = []
            self._snippet_parts = []
            self._in_h2 = False
            self._in_title_link = False
            return
        if self._algo_depth == 0:
            return
        if tag not in _VOID:
            if self._algo_depth > 0 and tag == "li":
                self._algo_depth += 1
            if self._caption_depth > 0:
                self._caption_depth += 1
        if tag == "h2":
            self._in_h2 = True
        if tag == "a" and self._in_h2 and not self._in_title_link:
            href = attrs_d.get("href")
            if href and href.startswith(("http://", "https://")):
                self._in_title_link = True
                self._current_href = href
                self._title_parts = []
        if tag == "div" and "b_caption" in classes and self._caption_depth == 0:
            self._caption_depth = 1
            self._snippet_parts = []

    def handle_endtag(self, tag: str) -> None:
        if self._algo_depth == 0:
            return
        if tag == "a" and self._in_title_link:
            self._in_title_link = False
        if tag == "h2":
            self._in_h2 = False
        if self._caption_depth > 0 and tag not in _VOID:
            self._caption_depth -= 1
        if tag == "li":
            self._algo_depth -= 1
            if self._algo_depth <= 0:
                title = "".join(self._title_parts).strip()
                target = (self._current_href or "").strip()
                snippet = "".join(self._snippet_parts).strip() or None
                if title and target.startswith(("http://", "https://")):
                    self.hits.append((title, target, snippet))
                self._algo_depth = 0
                self._caption_depth = 0
                self._current_href = None
                self._title_parts = []
                self._snippet_parts = []
                self._in_h2 = False
                self._in_title_link = False

    def handle_data(self, data: str) -> None:
        if self._in_title_link:
            self._title_parts.append(data)
        elif self._caption_depth > 0:
            self._snippet_parts.append(data)


def parse_bing_html(html: str) -> list[tuple[str, str, str | None]]:
    parser = _BingResultParser()
    try:
        parser.feed(html)
    except Exception:  # noqa: BLE001 — tolerate broken markup
        return []
    return parser.hits


@dataclass
class BingHtmlSearchProvider:
    """Runtime search — httpx + Bing HTML SERP (default cn.bing.com)."""

    provider_id: str = "bing_html"
    endpoint: str = _DEFAULT_ENDPOINT
    timeout_seconds: float = _DEFAULT_TIMEOUT
    user_agent: str = _DEFAULT_UA
    _client: httpx.Client | None = field(default=None, repr=False)

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                timeout=self.timeout_seconds,
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
            )
        return self._client

    def search(
        self, query: str, *, limit: int = 10
    ) -> Sequence[DiscoveredSiteCandidate]:
        q = query.strip()
        if not q:
            return ()
        resp = self._http().get(self.endpoint, params={"q": q})
        resp.raise_for_status()
        hits = parse_bing_html(resp.text)
        now = datetime.now(UTC)
        out: list[DiscoveredSiteCandidate] = []
        for title, url, snippet in hits[: max(0, limit)]:
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                continue
            base = f"{parsed.scheme}://{parsed.netloc}/"
            out.append(
                DiscoveredSiteCandidate(
                    id=uuid4(),
                    name=title[:120],
                    base_url=base,
                    snippet=snippet,
                    discovered_at=now,
                )
            )
        return tuple(out)

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None


def candidate_dict_shape(raw: dict[str, Any]) -> set[str]:
    """Shared shape for stub / live provider contract tests."""
    return set(raw.keys())
