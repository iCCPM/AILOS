"""Application layer — Command / Query boundary (T-W1 / TP-06).

Web and other Interface clients must go through this package. Domain internals
are never imported by ``apps/web``. Business Command side-effects belong to
later TPs; handlers here only validate envelope shape and refuse writes.
"""

from ailos_api.application.commands import (
    CommandNotImplementedError,
    CommandRejected,
    CommandResult,
    dispatch_command,
)
from ailos_api.application.queries import (
    QueryGateway,
    get_query_gateway,
)

__all__ = [
    "CommandNotImplementedError",
    "CommandRejected",
    "CommandResult",
    "QueryGateway",
    "dispatch_command",
    "get_query_gateway",
]
