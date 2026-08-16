"""TP-26 httpx fetcher helpers — offline HTML extraction (no network)."""

from __future__ import annotations

from ailos_api.http_fetcher import extract_main_text, extract_same_origin_links


def test_extract_main_text_strips_scripts() -> None:
    html = """
    <html><head><script>evil()</script><style>.x{}</style></head>
    <body><h1>题干</h1><p>一元二次方程</p></body></html>
    """
    text = extract_main_text(html)
    assert "evil" not in text
    assert "题干" in text
    assert "一元二次方程" in text


def test_extract_same_origin_links() -> None:
    html = """
    <a href="/a">a</a>
    <a href="https://other.test/x">skip</a>
    <a href="https://fixtures.ailos.local/math/b">b</a>
    <a href="c">rel</a>
    """
    links = extract_same_origin_links(html, "https://fixtures.ailos.local/math/")
    assert "https://fixtures.ailos.local/a" in links
    assert "https://fixtures.ailos.local/math/b" in links
    assert "https://fixtures.ailos.local/math/c" in links
    assert all("other.test" not in u for u in links)
