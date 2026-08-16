"""DuckDuckGo HTML search provider — no API key (TP-27).

CI must force StubSiteSearchProvider via ``AILOS_CONTENT_SEARCH=stub``.
Parses html.duckduckgo.com results with stdlib HTMLParser only.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
from uuid import uuid4

import httpx
from ailos_domain.content.discovery import DiscoveredSiteCandidate

_RESULT_HREF_RE = re.compile(r"^//duckduckgo\.com/l/\?|/l/\?")


class _DdgResultParser(HTMLParser):
    """Collect result title + uddg target URL from DDG HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.hits: list[tuple[str, str, str | None]] = []
        self._in_result_link = False
        self._current_href: str | None = None
        self._title_parts: list[str] = []
        self._snippet_parts: list[str] = []
        self._in_snippet = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_d = {k.lower(): v for k, v in attrs}
        classes = (attrs_d.get("class") or "").split()
        if tag == "a" and "result__a" in classes:
            self._in_result_link = True
            self._current_href = attrs_d.get("href")
            self._title_parts = []
        if tag in {"a", "td", "div"} and "result__snippet" in classes:
            self._in_snippet = True
            self._snippet_parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_result_link:
            title = "".join(self._title_parts).strip()
            target = _unwrap_uddg(self._current_href or "")
            snippet = "".join(self._snippet_parts).strip() or None
            if title and target:
                self.hits.append((title, target, snippet))
            self._in_result_link = False
            self._current_href = None
            self._title_parts = []
        if tag in {"a", "td", "div"} and self._in_snippet:
            self._in_snippet = False

    def handle_data(self, data: str) -> None:
        if self._in_result_link:
            self._title_parts.append(data)
        elif self._in_snippet:
            self._snippet_parts.append(data)


def _unwrap_uddg(href: str) -> str | None:
    if not href:
        return None
    # Absolute redirect: //duckduckgo.com/l/?uddg=<encoded>
    if "uddg=" in href:
        parsed = urlparse(href if "://" in href else f"https:{href}")
        qs = parse_qs(parsed.query)
        vals = qs.get("uddg") or []
        if vals:
            return unquote(vals[0])
    if href.startswith("http://") or href.startswith("https://"):
        return href
    return None


def parse_ddg_html(html: str) -> list[tuple[str, str, str | None]]:
    parser = _DdgResultParser()
    try:
        parser.feed(html)
    except Exception:  # noqa: BLE001
        return []
    return parser.hits


@dataclass
class DuckDuckGoHtmlSearchProvider:
    """Runtime search — httpx + DuckDuckGo HTML endpoint."""

    provider_id: str = "duckduckgo_html"
    timeout_seconds: float = 15.0
    user_agent: str = "AILOS-ContentBot/0.1 (+local; polite crawl)"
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
        resp = self._http().post(
            "https://html.duckduckgo.com/html/",
            data={"q": q},
        )
        resp.raise_for_status()
        hits = parse_ddg_html(resp.text)
        now = datetime.now(UTC)
        out: list[DiscoveredSiteCandidate] = []
        for title, url, snippet in hits[: max(0, limit)]:
            # Prefer registrable origin as base_url for site_source.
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
