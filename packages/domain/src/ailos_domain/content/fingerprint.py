"""Stem fingerprint — normalized hash (CONTENT_ENGINE §2 Deduplication)."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[，。；：、！？「」『』（）()\[\]【】{}<>《》\"'`~…·•\-_=+|\\/]")


def normalize_stem(stem: str) -> str:
    """Deterministic stem normalization for fingerprinting."""
    text = unicodedata.normalize("NFKC", stem).strip().lower()
    text = _PUNCT_RE.sub("", text)
    text = _WS_RE.sub("", text)
    return text


def stem_fingerprint(stem: str) -> str:
    """SHA-256 hex of normalized stem — UNIQUE among published items."""
    normalized = normalize_stem(stem)
    if not normalized:
        raise ValueError("cannot fingerprint empty normalized stem")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
