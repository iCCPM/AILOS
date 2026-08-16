"""Force offline StubFetcher for all API pytest sessions (TP-26)."""

from __future__ import annotations

import os

# Must be set before content_runtime builds an engine.
os.environ.setdefault("AILOS_CONTENT_FETCHER", "stub")
