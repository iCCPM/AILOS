"""EmotionService — rule writes only; AI via hybrid_commit with behavior evidence (铁律 8)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from ailos_domain.emotion.errors import EmotionProposalRejected
from ailos_domain.emotion.load_reduction import (
    LoadReductionPolicy,
    evaluate_load_reduction,
)
from ailos_domain.emotion.models import (
    EMOTION_RULE_VERSION,
    SOURCE_HYBRID,
    SOURCE_RULE,
    BehaviorSignal,
    EmotionRegistry,
    EmotionState,
    initial_emotion_state,
    utc_now,
)
from ailos_domain.emotion.rules import (
    apply_decay_once,
    apply_signal_deltas,
    blend_hybrid,
    extract_proposal_dims,
    normalize_behavior_event_ids,
    parse_behavior_signal,
)
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import InMemoryEventStore

# EVENT_MODEL §1 — do not invent names.
EVENT_EMOTION_STATE_UPDATED = "EmotionStateUpdated"
PRODUCER = "emotion.rules"


@dataclass(frozen=True, slots=True)
class EmotionUpdateResult:
    state: EmotionState
    event: EventEnvelope
    load_reduction: LoadReductionPolicy


@dataclass
class EmotionService:
    """Sole writer for emotion_state five dims. No LLM UPDATE path."""

    store: InMemoryEventStore
    registry: EmotionRegistry = field(default_factory=EmotionRegistry)

    def get(self, student_id: UUID) -> EmotionState | None:
        return self.registry.get(student_id)

    def get_or_init(
        self, student_id: UUID, *, at: datetime | None = None
    ) -> EmotionState:
        existing = self.registry.get(student_id)
        if existing is not None:
            return existing
        state = initial_emotion_state(student_id, at=at)
        self.registry.put(state)
        return state

    def load_reduction_for(self, student_id: UUID) -> LoadReductionPolicy:
        return evaluate_load_reduction(self.registry.get(student_id))

    def apply_calendar_decay(
        self,
        student_id: UUID,
        *,
        on_date: date,
        now: datetime | None = None,
    ) -> EmotionUpdateResult | None:
        """Apply one decay step per missed calendar day (toward 0.5)."""
        clock = now or utc_now()
        state = self.get_or_init(student_id, at=clock)
        last = self.registry.last_decay_date(student_id)
        if last is None:
            # First call: establish baseline without mutating dims.
            self.registry.mark_decayed(student_id, on_date)
            return None
        if on_date <= last:
            return None

        dims = {d: state.dim(d) for d in (
            "confidence",
            "frustration",
            "anxiety",
            "boredom",
            "engagement",
        )}
        cursor = last + timedelta(days=1)
        days = 0
        while cursor <= on_date:
            probe = state.with_dims(
                source=SOURCE_RULE,
                last_event_id=state.last_event_id,
                updated_at=clock,
                **dims,
            )
            dims = apply_decay_once(probe)
            days += 1
            cursor += timedelta(days=1)

        if days == 0:
            return None

        return self._persist(
            student_id=student_id,
            dims=dims,
            source=SOURCE_RULE,
            clock=clock,
            reason="calendar_decay",
            extra={
                "decay_days": days,
                "on_date": on_date.isoformat(),
                "rule_version": EMOTION_RULE_VERSION,
            },
            ai_proposal=None,
            mark_decay=on_date,
        )

    def apply_behavior(
        self,
        student_id: UUID,
        *,
        signals: Sequence[BehaviorSignal | str],
        behavior_event_ids: Sequence[str | UUID],
        now: datetime | None = None,
        decay_on: date | None = None,
    ) -> EmotionUpdateResult:
        """Rule path: require at least one behavior event id as evidence."""
        evidence = normalize_behavior_event_ids(behavior_event_ids)
        if not evidence:
            raise EmotionProposalRejected(
                "behavior write requires non-empty behavior_event_ids"
            )
        parsed = [parse_behavior_signal(s) for s in signals]
        if not parsed:
            raise EmotionProposalRejected("behavior write requires at least one signal")

        clock = now or utc_now()
        if decay_on is not None:
            self.apply_calendar_decay(student_id, on_date=decay_on, now=clock)

        state = self.get_or_init(student_id, at=clock)
        dims = apply_signal_deltas(
            {d: state.dim(d) for d in (
                "confidence",
                "frustration",
                "anxiety",
                "boredom",
                "engagement",
            )},
            parsed,
        )
        return self._persist(
            student_id=student_id,
            dims=dims,
            source=SOURCE_RULE,
            clock=clock,
            reason="behavior_rule",
            extra={
                "signals": [s.value for s in parsed],
                "behavior_event_ids": list(evidence),
                "rule_version": EMOTION_RULE_VERSION,
            },
            ai_proposal=None,
        )

    def hybrid_commit(
        self,
        student_id: UUID,
        *,
        proposal: Mapping[str, Any],
        behavior_event_ids: Sequence[str | UUID],
        now: datetime | None = None,
        decay_on: date | None = None,
    ) -> EmotionUpdateResult:
        """AI EmotionProposal → commit only with behavior event evidence (AC1 / 铁律 8).

        Without behavior_event_ids the five dims are **not** written (no EmotionStateUpdated).
        """
        evidence = normalize_behavior_event_ids(behavior_event_ids)
        if not evidence:
            raise EmotionProposalRejected(
                "AI emotion proposal refused: no behavior event evidence — dims not persisted"
            )
        proposal_dims = extract_proposal_dims(proposal)
        if not proposal_dims:
            raise EmotionProposalRejected(
                "AI emotion proposal has no valid dimension fields"
            )

        clock = now or utc_now()
        if decay_on is not None:
            self.apply_calendar_decay(student_id, on_date=decay_on, now=clock)

        state = self.get_or_init(student_id, at=clock)
        rule_dims = {
            d: state.dim(d)
            for d in (
                "confidence",
                "frustration",
                "anxiety",
                "boredom",
                "engagement",
            )
        }
        dims = blend_hybrid(rule_dims, proposal_dims)
        return self._persist(
            student_id=student_id,
            dims=dims,
            source=SOURCE_HYBRID,
            clock=clock,
            reason="hybrid_commit",
            extra={
                "behavior_event_ids": list(evidence),
                "rule_version": EMOTION_RULE_VERSION,
                "proposal_dims": proposal_dims,
            },
            ai_proposal=dict(proposal),
        )

    def _persist(
        self,
        *,
        student_id: UUID,
        dims: Mapping[str, float],
        source: str,
        clock: datetime,
        reason: str,
        extra: Mapping[str, Any],
        ai_proposal: Mapping[str, Any] | None,
        mark_decay: date | None = None,
    ) -> EmotionUpdateResult:
        event = EventEnvelope.create(
            event_type=EVENT_EMOTION_STATE_UPDATED,
            student_id=student_id,
            producer_context=PRODUCER,
            payload={
                "reason": reason,
                "source": source,
                "dims": {k: round(float(v), 4) for k, v in dims.items()},
                **dict(extra),
            },
            occurred_at=clock,
        )
        self.store.append(event)
        prev = self.get_or_init(student_id, at=clock)
        state = prev.with_dims(
            source=source,
            last_event_id=event.event_id,
            updated_at=clock,
            ai_proposal=ai_proposal,
            **{k: float(v) for k, v in dims.items()},
        )
        self.registry.put(state)
        if mark_decay is not None:
            self.registry.mark_decayed(student_id, mark_decay)
        return EmotionUpdateResult(
            state=state,
            event=event,
            load_reduction=evaluate_load_reduction(state),
        )
