"""Runtime httpx ContentFetcher + stdlib HTML body extraction (TP-26/27).

CI must not import this path — tests force StubFetcher / recorded fixtures via
``AILOS_CONTENT_FETCHER=stub``. No unapproved scraping libraries.
Politeness: crawl_policy intervals (caller) + robots.txt check before GET.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from ailos_domain.content.ports import FetchResult

_SCRIPT_STYLE_RE = re.compile(
    r"(?is)<(script|style|noscript)[^>]*>.*?</\1>"
)
_TAG_RE = re.compile(r"(?s)<[^>]+>")
_WS_RE = re.compile(r"[ \t]+\n")
_BLANK_RE = re.compile(r"\n{3,}")


class _LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        for key, val in attrs:
            if key.lower() == "href" and val:
                self.hrefs.append(val)


def extract_main_text(html: str) -> str:
    """Lightweight HTML → visible text (stdlib only)."""
    cleaned = _SCRIPT_STYLE_RE.sub(" ", html)
    text = _TAG_RE.sub("\n", cleaned)
    text = (
        text.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
    )
    text = _WS_RE.sub("\n", text)
    text = _BLANK_RE.sub("\n\n", text)
    return text.strip()


def extract_same_origin_links(html: str, base_url: str) -> tuple[str, ...]:
    parser = _LinkCollector()
    try:
        parser.feed(html)
    except Exception:  # noqa: BLE001 — tolerate broken markup
        return ()
    base = urlparse(base_url)
    out: list[str] = []
    seen: set[str] = set()
    for href in parser.hrefs:
        abs_url = urljoin(base_url, href)
        parsed = urlparse(abs_url)
        if parsed.scheme not in {"http", "https"}:
            continue
        if parsed.netloc != base.netloc:
            continue
        clean = parsed._replace(fragment="").geturl()
        if clean in seen or clean.rstrip("/") == base_url.rstrip("/"):
            continue
        seen.add(clean)
        out.append(clean)
    return tuple(out)


class RobotsDisallowed(RuntimeError):
    """Raised when robots.txt disallows the requested path."""


class ContentFetchError(RuntimeError):
    """Transport failure with a stable detail code for console / Command results."""

    def __init__(self, detail: str, message: str) -> None:
        self.detail = detail
        super().__init__(f"{detail}: {message}")


def _raise_classified_fetch(exc: BaseException, *, url: str) -> None:
    from ailos_api.network_errors import classify_network_error

    detail, message = classify_network_error(exc, kind="fetch")
    raise ContentFetchError(detail, f"{message} ({url})") from exc


class HttpxContentFetcher:
    """Live open-page fetcher — respects crawl_policy throttling + robots.txt."""

    def __init__(
        self,
        *,
        timeout: float = 20.0,
        client: httpx.Client | None = None,
        user_agent: str = "AILOS-ContentFetcher/1.0 (family-local)",
        respect_robots: bool = True,
    ) -> None:
        self._owns_client = client is None
        self._user_agent = user_agent
        self._respect_robots = respect_robots
        self._robots_cache: dict[str, RobotFileParser] = {}
        self._client = client or httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": user_agent},
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _robots_allows(self, url: str) -> bool:
        if not self._respect_robots:
            return True
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        rp = self._robots_cache.get(origin)
        if rp is None:
            rp = RobotFileParser()
            robots_url = urljoin(origin + "/", "robots.txt")
            try:
                res = self._client.get(robots_url)
                if res.status_code >= 400:
                    rp.parse([])
                else:
                    rp.parse(res.text.splitlines())
            except Exception:  # noqa: BLE001
                rp.parse([])
            self._robots_cache[origin] = rp
        return bool(rp.can_fetch(self._user_agent, url))

    def fetch(self, url: str) -> FetchResult:
        if not self._robots_allows(url):
            raise RobotsDisallowed(f"robots.txt disallows {url}")
        try:
            res = self._client.get(url)
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, (httpx.HTTPError, OSError)):
                _raise_classified_fetch(exc, url=url)
            raise
        if res.status_code < 200 or res.status_code >= 300:
            raise ContentFetchError(
                f"fetch_http_{res.status_code}",
                f"HTTP {res.status_code} for {url}",
            )
        ctype = res.headers.get("content-type", "text/plain")
        raw = res.text
        if "html" in ctype.lower() or "<html" in raw[:200].lower():
            body = extract_main_text(raw)
        else:
            body = raw
        meta: dict[str, Any] = {"final_url": str(res.url)}
        return FetchResult(
            url=url,
            body_text=body,
            content_type=ctype.split(";")[0].strip() or "text/plain",
            status_code=res.status_code,
            meta=meta,
        )

    def list_candidate_urls(self, base_url: str) -> Sequence[str]:
        if not self._robots_allows(base_url):
            return ()
        try:
            res = self._client.get(base_url)
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, (httpx.HTTPError, OSError)):
                _raise_classified_fetch(exc, url=base_url)
            raise
        if res.status_code < 200 or res.status_code >= 300:
            raise ContentFetchError(
                f"fetch_http_{res.status_code}",
                f"HTTP {res.status_code} for {base_url}",
            )
        ctype = res.headers.get("content-type", "")
        if "html" not in ctype.lower() and "<html" not in res.text[:200].lower():
            return (base_url,)
        links = extract_same_origin_links(res.text, str(res.url))
        if not links:
            return (base_url,)
        return links
