"""Deterministic event replay (T-D1). Never calls an LLM."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol
from uuid import UUID

from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import InMemoryEventStore

# Payload keys that may appear on AI events but must never affect replayed state.
_AI_IGNORABLE_KEYS = frozenset(
    {
        "ai_raw",
        "ai_text",
        "proposal_text",
        "model_response",
        "llm_output",
    }
)


class LlmClient(Protocol):
    """Any LLM adapter. Replay must never invoke this."""

    def complete(self, prompt: str) -> str: ...


class LlmMustNotBeCalledError(RuntimeError):
    """Replay / projection touched an LLM — violates T-D1."""


@dataclass
class GuardedLlm:
    """Test double: any call fails hard."""

    calls: int = 0

    def complete(self, prompt: str) -> str:
        self.calls += 1
        raise LlmMustNotBeCalledError(f"LLM invoked during replay: {prompt[:80]!r}")


@dataclass(frozen=True, slots=True)
class ProjectionState:
    """Minimal foldable projection for empty-domain consistency checks."""

    applied_count: int = 0
    last_event_id: UUID | None = None
    event_type_counts: Mapping[str, int] = field(default_factory=dict)
    committed_facts: Mapping[str, Any] = field(default_factory=dict)
    ignored_ai_event_ids: tuple[UUID, ...] = ()

    def fingerprint(self) -> tuple[object, ...]:
        return (
            self.applied_count,
            str(self.last_event_id) if self.last_event_id else None,
            tuple(sorted(self.event_type_counts.items())),
            tuple(sorted((k, repr(v)) for k, v in self.committed_facts.items())),
            tuple(str(i) for i in self.ignored_ai_event_ids),
        )


def _strip_ai_noise(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in payload.items() if k not in _AI_IGNORABLE_KEYS}


def apply_event(state: ProjectionState, event: EventEnvelope) -> ProjectionState:
    """Pure fold. AIProposalRejected / raw AI text do not change committed facts."""
    counts = dict(state.event_type_counts)
    counts[event.event_type] = counts.get(event.event_type, 0) + 1
    ignored = list(state.ignored_ai_event_ids)
    facts = dict(state.committed_facts)

    if event.event_type == "AIProposalRejected":
        ignored.append(event.event_id)
    elif event.event_type == "AIProposalCommitted":
        cleaned = _strip_ai_noise(event.payload)
        # Only deterministic commit result keys land in state.
        commit = cleaned.get("committed")
        if isinstance(commit, Mapping):
            for key, value in commit.items():
                facts[str(key)] = value
        elif "fact_key" in cleaned and "fact_value" in cleaned:
            facts[str(cleaned["fact_key"])] = cleaned["fact_value"]
    else:
        cleaned = _strip_ai_noise(event.payload)
        if cleaned:
            facts[f"{event.event_type}:{event.event_id}"] = cleaned

    return ProjectionState(
        applied_count=state.applied_count + 1,
        last_event_id=event.event_id,
        event_type_counts=counts,
        committed_facts=facts,
        ignored_ai_event_ids=tuple(ignored),
    )


def replay(
    store: InMemoryEventStore,
    student_id: UUID,
    *,
    llm: LlmClient | None = None,
) -> ProjectionState:
    """Replay student events in append order. `llm` must never be used."""
    del llm  # Explicit: replay path does not call models (T-D1).
    state = ProjectionState()
    for event in store.list_for_student(student_id):
        state = apply_event(state, event)
    return state


def replay_twice_consistent(store: InMemoryEventStore, student_id: UUID) -> bool:
    first = replay(store, student_id)
    second = replay(store, student_id)
    return first.fingerprint() == second.fingerprint()
