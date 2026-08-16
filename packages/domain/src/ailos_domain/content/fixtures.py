"""Offline recorded crawl fixtures — never hit the network (TP-21)."""

from __future__ import annotations

from ailos_domain.content.ports import FetchResult, StubFetcher

FIXTURE_BASE = "https://fixtures.ailos.local/math"

PAGE_V1 = f"{FIXTURE_BASE}/quad-v1"
PAGE_V1_DUP = f"{FIXTURE_BASE}/quad-v1-mirror"  # same stem → same fingerprint
PAGE_V2 = f"{FIXTURE_BASE}/quad-v2"

STEM_V1 = "一元二次方程 x^2 - 5x + 6 = 0 的两根之和是多少？"
STEM_V2 = "用求根公式解 x^2 - 2x - 3 = 0，写出两根。"


def load_recorded_fetcher() -> StubFetcher:
    """Recorded HTML/text fixtures for incremental crawl tests."""
    body_v1 = (
        f"{STEM_V1}\n"
        "A. 5\nB. 6\nC. -5\nD. 1\n"
        "答案: A\n"
        "解析: 韦达定理两根之和为 5。\n"
    )
    body_v1_dup = (
        f"{STEM_V1}\n"  # identical stem → fingerprint hit
        "A. 5\nB. 6\nC. -5\nD. 1\n"
        "答案: A\n"
    )
    body_v2 = (
        f"{STEM_V2}\n"
        "答案: 3,-1\n"
        "解析: 公式法。\n"
    )
    return StubFetcher(
        pages={
            PAGE_V1: FetchResult(url=PAGE_V1, body_text=body_v1, content_type="text/plain"),
            PAGE_V1_DUP: FetchResult(
                url=PAGE_V1_DUP, body_text=body_v1_dup, content_type="text/plain"
            ),
            PAGE_V2: FetchResult(url=PAGE_V2, body_text=body_v2, content_type="text/plain"),
        },
        listings={
            FIXTURE_BASE: (PAGE_V1, PAGE_V2),
            f"{FIXTURE_BASE}/incremental": (PAGE_V1, PAGE_V1_DUP, PAGE_V2),
        },
    )
