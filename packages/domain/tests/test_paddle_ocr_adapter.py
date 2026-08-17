"""Unit tests for PaddleOCR adapter parsing / cache helpers (no paddle install)."""

from __future__ import annotations

import os

from ailos_domain.ai.paddle_ocr import (
    _parse_predict_items,
    ensure_paddlex_ascii_cache,
)


def test_parse_predict_items_from_res_dict() -> None:
    lines, scores = _parse_predict_items(
        {
            "res": {
                "rec_texts": ["一元二次方程", "答案：B"],
                "rec_scores": [0.95, 0.99],
            }
        }
    )
    assert lines == ["一元二次方程", "答案：B"]
    assert scores == [0.95, 0.99]


def test_parse_predict_items_legacy_rows() -> None:
    legacy = [
        [
            [[0, 0], [1, 0], [1, 1], [0, 1]],
            ("hello", 0.88),
        ]
    ]
    lines, scores = _parse_predict_items([legacy])
    assert lines == ["hello"]
    assert scores == [0.88]


def test_ensure_paddlex_ascii_cache_respects_existing_ascii(monkeypatch) -> None:
    # Must be ASCII-only: pytest tmp_path often lives under a non-ASCII Windows home.
    ascii_dir = r"D:\cursor\ailos\.paddlex_cache"
    monkeypatch.setenv("PADDLE_PDX_CACHE_HOME", ascii_dir)
    assert ensure_paddlex_ascii_cache() is None
    assert os.environ["PADDLE_PDX_CACHE_HOME"] == ascii_dir


def test_ensure_paddlex_ascii_cache_overrides_non_ascii_env(monkeypatch) -> None:
    monkeypatch.setenv("PADDLE_PDX_CACHE_HOME", r"D:\临时\paddlex")
    monkeypatch.setenv("AILOS_PADDLEX_CACHE", r"D:\cursor\ailos\.paddlex_cache")
    overridden = ensure_paddlex_ascii_cache()
    assert overridden == r"D:\cursor\ailos\.paddlex_cache"
    assert os.environ["PADDLE_PDX_CACHE_HOME"] == r"D:\cursor\ailos\.paddlex_cache"
