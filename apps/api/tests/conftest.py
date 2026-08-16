"""Force offline StubFetcher + in-memory EventStore for API pytest (TP-25/26).

Persistence tests that need Postgres set AILOS_EVENT_STORE=postgres themselves
and require AILOS_DATABASE_URL.
"""

from __future__ import annotations

import os

# Must be set before content_runtime / event_store factories build singletons.
os.environ.setdefault("AILOS_CONTENT_FETCHER", "stub")
os.environ.setdefault("AILOS_CONTENT_SEARCH", "stub")
os.environ.setdefault("AILOS_CRAWL_LOOP", "0")
os.environ.setdefault("AILOS_EVENT_STORE", "memory")
