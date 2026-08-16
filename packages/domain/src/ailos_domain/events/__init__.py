"""Event store + deterministic replay (TP-03)."""

from ailos_domain.events.envelope import SCHEMA_VERSION, EventEnvelope
from ailos_domain.events.replay import (
    GuardedLlm,
    LlmMustNotBeCalledError,
    ProjectionState,
    apply_event,
    replay,
    replay_twice_consistent,
)
from ailos_domain.events.store import EventMutationError, InMemoryEventStore

__all__ = [
    "SCHEMA_VERSION",
    "EventEnvelope",
    "EventMutationError",
    "GuardedLlm",
    "InMemoryEventStore",
    "LlmMustNotBeCalledError",
    "ProjectionState",
    "apply_event",
    "replay",
    "replay_twice_consistent",
]
