"""Classify httpx / network failures for Content Engine commands (TP-33).

Never leak raw stack traces to HTTP 500 for discover/fetch paths — callers map
these into CommandResult(status=\"error\", detail=<code>).
"""

from __future__ import annotations

from typing import Any

import httpx


def classify_network_error(exc: BaseException, *, kind: str) -> tuple[str, str]:
    """Return ``(detail_code, human_message)`` for search/fetch failures.

    ``kind`` is ``search`` or ``fetch`` — prefixes detail codes accordingly.
    """
    prefix = "search" if kind == "search" else "fetch"
    if isinstance(exc, httpx.HTTPStatusError):
        status = int(exc.response.status_code) if exc.response is not None else 0
        code = f"{prefix}_http_{status}" if status else f"{prefix}_http_error"
        return code, f"{kind} HTTP {status or 'error'}: {exc}"
    if isinstance(exc, httpx.TimeoutException):
        return f"{prefix}_timeout", f"{kind} timed out: {exc}"
    # ConnectError covers many SSL reset / connection refused cases.
    if isinstance(exc, httpx.ConnectError):
        msg = str(exc).lower()
        if "ssl" in msg or "certificate" in msg:
            return f"{prefix}_ssl_error", f"{kind} SSL/TLS failure: {exc}"
        return f"{prefix}_network_error", f"{kind} connection failed: {exc}"
    if isinstance(exc, httpx.NetworkError):
        return f"{prefix}_network_error", f"{kind} network error: {exc}"
    # ssl.SSLError sometimes bubbles without httpx wrap.
    name = type(exc).__name__
    if "SSL" in name or "ssl" in str(exc).lower():
        return f"{prefix}_ssl_error", f"{kind} SSL/TLS failure: {exc}"
    return f"{prefix}_error", f"{kind} failed: {exc}"


def network_error_payload(
    *,
    detail: str,
    message: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "ok": False,
        "error": message,
        "detail": detail,
    }
    if extra:
        body.update(extra)
    return body
