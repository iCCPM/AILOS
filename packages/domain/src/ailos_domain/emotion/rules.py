"""emotion-rule:v1 — decay + behavior deltas (DETERMINISTIC_AI_BOUNDARY)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ailos_domain.emotion.models import (
    EMOTION_DIMS,
    SIGNAL_DELTAS,
    BehaviorSignal,
    EmotionState,
    clamp01,
    decay_toward_neutral,
)


def parse_behavior_signal(raw: str | BehaviorSignal) -> BehaviorSignal:
    if isinstance(raw, BehaviorSignal):
        return raw
    return BehaviorSignal(str(raw))


def apply_decay_once(state: EmotionState) -> dict[str, float]:
    """Return dim map after one calendar-day decay toward 0.5."""
    return {d: decay_toward_neutral(state.dim(d)) for d in EMOTION_DIMS}


def apply_signal_deltas(
    dims: Mapping[str, float],
    signals: Sequence[BehaviorSignal | str],
) -> dict[str, float]:
    """Accumulate deterministic deltas; clamp to [0, 1]."""
    out = {d: float(dims[d]) for d in EMOTION_DIMS}
    for raw in signals:
        signal = parse_behavior_signal(raw)
        for dim, delta in SIGNAL_DELTAS[signal].items():
            out[dim] = clamp01(out[dim] + float(delta))
    return out


def extract_proposal_dims(proposal: Mapping[str, Any]) -> dict[str, float]:
    """Pull 0–1 emotion dims from an AI EmotionProposal payload."""
    out: dict[str, float] = {}
    nested = proposal.get("dims") if isinstance(proposal.get("dims"), Mapping) else proposal
    for dim in EMOTION_DIMS:
        if dim in nested:
            out[dim] = clamp01(float(nested[dim]))
    return out


def blend_hybrid(
    rule_dims: Mapping[str, float],
    proposal_dims: Mapping[str, float],
) -> dict[str, float]:
    """Hybrid commit: proposal dims override only provided keys; rest keep rule."""
    out = {d: float(rule_dims[d]) for d in EMOTION_DIMS}
    for dim, value in proposal_dims.items():
        out[dim] = clamp01(value)
    return out


def normalize_behavior_event_ids(ids: Iterable[str | Any]) -> tuple[str, ...]:
    cleaned: list[str] = []
    for item in ids:
        text = str(item).strip()
        if text:
            cleaned.append(text)
    return tuple(cleaned)
