"""Event store + deterministic replay (TP-03 / TP-25)."""

from ailos_domain.events.envelope import SCHEMA_VERSION, EventEnvelope
from ailos_domain.events.postgres_store import PostgresEventStore
from ailos_domain.events.replay import (
    GuardedLlm,
    LlmMustNotBeCalledError,
    ProjectionState,
    apply_event,
    replay,
    replay_twice_consistent,
)
from ailos_domain.events.store import EventMutationError, EventStore, InMemoryEventStore

__all__ = [
    "SCHEMA_VERSION",
    "EventEnvelope",
    "EventMutationError",
    "EventStore",
    "GuardedLlm",
    "InMemoryEventStore",
    "LlmMustNotBeCalledError",
    "PostgresEventStore",
    "ProjectionState",
    "apply_event",
    "replay",
    "replay_twice_consistent",
]
