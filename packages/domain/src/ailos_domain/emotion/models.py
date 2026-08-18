"""EmotionState — Twin Emotion Layer (DATABASE_SCHEMA §8 / Twin v2)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

EMOTION_RULE_VERSION = "emotion-rule:v1"
NEUTRAL = 0.5
DECAY_FACTOR = 0.85

# Planning load-reduction thresholds (Twin v2 Emotion Layer).
PLANNING_LOAD_THRESHOLD = 0.7

# Hard L4 for load-reduction ban (KnowledgePoint.difficulty).
HARD_L4_DIFFICULTY = 0.7

# Session shortening when load-reduction active (does not change priority semantics).
LOAD_REDUCTION_SESSION_SCALE = 0.6

SOURCE_RULE = "rule"
SOURCE_HYBRID = "hybrid_commit"

EMOTION_DIMS: tuple[str, ...] = (
    "confidence",
    "frustration",
    "anxiety",
    "boredom",
    "engagement",
)


class BehaviorSignal(StrEnum):
    """Deterministic behavior → emotion deltas (Twin v2 Emotion Layer table)."""

    CONSECUTIVE_FAILURE = "consecutive_failure"
    HIGH_HINT_STILL_WRONG = "high_hint_still_wrong"
    EXAM_48H_SKIP_SUMMATIVE = "exam_48h_skip_summative"
    GREEN_MASTERY_GRIND = "green_mastery_grind"
    ULTRA_SHORT_SESSION = "ultra_short_session"
    CHAIN_TASK_COMPLETED = "chain_task_completed"
    VOLUNTARY_OVERTIME = "voluntary_overtime"
    INDEPENDENT_CORRECT_STREAK = "independent_correct_streak"


# emotion-rule:v1 fixed deltas (clamped after apply).
SIGNAL_DELTAS: Mapping[BehaviorSignal, Mapping[str, float]] = {
    BehaviorSignal.CONSECUTIVE_FAILURE: {"frustration": 0.08},
    BehaviorSignal.HIGH_HINT_STILL_WRONG: {"frustration": 0.06},
    BehaviorSignal.EXAM_48H_SKIP_SUMMATIVE: {"anxiety": 0.12},
    BehaviorSignal.GREEN_MASTERY_GRIND: {"boredom": 0.07},
    BehaviorSignal.ULTRA_SHORT_SESSION: {"boredom": 0.05},
    BehaviorSignal.CHAIN_TASK_COMPLETED: {"engagement": 0.06},
    BehaviorSignal.VOLUNTARY_OVERTIME: {"engagement": 0.04},
    BehaviorSignal.INDEPENDENT_CORRECT_STREAK: {"confidence": 0.07},
}


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def decay_toward_neutral(value: float, *, factor: float = DECAY_FACTOR) -> float:
    """One calendar-day decay: v := 0.5 + (v-0.5)*0.85 (Twin v2)."""
    return clamp01(NEUTRAL + (float(value) - NEUTRAL) * factor)


def utc_now() -> datetime:
    return datetime.now(UTC)


def new_placeholder_event_id() -> UUID:
    return uuid4()


@dataclass(frozen=True, slots=True)
class EmotionState:
    """Current emotion_state row — field names match DATABASE_SCHEMA §8 / contracts."""

    student_id: UUID
    confidence: float
    frustration: float
    anxiety: float
    boredom: float
    engagement: float
    source: str
    ai_proposal: Mapping[str, Any] | None
    updated_at: datetime
    last_event_id: UUID

    def __post_init__(self) -> None:
        for name in EMOTION_DIMS:
            v = getattr(self, name)
            if not (0.0 <= float(v) <= 1.0):
                raise ValueError(f"{name} must be in [0, 1]")
        if self.source not in {SOURCE_RULE, SOURCE_HYBRID}:
            raise ValueError(f"illegal emotion source {self.source!r}")
        if self.ai_proposal is not None:
            object.__setattr__(self, "ai_proposal", dict(self.ai_proposal))
        if self.updated_at.tzinfo is None:
            raise ValueError("updated_at must be timezone-aware")

    def dim(self, name: str) -> float:
        return float(getattr(self, name))

    def with_dims(
        self,
        *,
        source: str,
        last_event_id: UUID,
        updated_at: datetime | None = None,
        ai_proposal: Mapping[str, Any] | None = None,
        **dims: float,
    ) -> EmotionState:
        payload = {d: self.dim(d) for d in EMOTION_DIMS}
        for k, v in dims.items():
            if k not in EMOTION_DIMS:
                raise ValueError(f"unknown emotion dim {k!r}")
            payload[k] = clamp01(v)
        return replace(
            self,
            confidence=payload["confidence"],
            frustration=payload["frustration"],
            anxiety=payload["anxiety"],
            boredom=payload["boredom"],
            engagement=payload["engagement"],
            source=source,
            ai_proposal=dict(ai_proposal) if ai_proposal is not None else None,
            updated_at=updated_at or utc_now(),
            last_event_id=last_event_id,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": str(self.student_id),
            "confidence": round(self.confidence, 2),
            "frustration": round(self.frustration, 2),
            "anxiety": round(self.anxiety, 2),
            "boredom": round(self.boredom, 2),
            "engagement": round(self.engagement, 2),
            "source": self.source,
            "ai_proposal": dict(self.ai_proposal) if self.ai_proposal else None,
            "updated_at": self.updated_at.isoformat().replace("+00:00", "Z"),
            "last_event_id": str(self.last_event_id),
        }


def initial_emotion_state(student_id: UUID, *, at: datetime | None = None) -> EmotionState:
    """Neutral baseline before any rule/hybrid write."""
    clock = at or utc_now()
    return EmotionState(
        student_id=student_id,
        confidence=NEUTRAL,
        frustration=NEUTRAL,
        anxiety=NEUTRAL,
        boredom=NEUTRAL,
        engagement=NEUTRAL,
        source=SOURCE_RULE,
        ai_proposal=None,
        updated_at=clock,
        last_event_id=new_placeholder_event_id(),
    )


@dataclass
class EmotionRegistry:
    """In-memory current emotion_state rows + last decay calendar date."""

    _by_student: dict[UUID, EmotionState] = field(default_factory=dict)
    _last_decay_date: dict[UUID, date] = field(default_factory=dict)

    def get(self, student_id: UUID) -> EmotionState | None:
        return self._by_student.get(student_id)

    def put(self, state: EmotionState) -> None:
        self._by_student[state.student_id] = state

    def require(self, student_id: UUID) -> EmotionState:
        state = self.get(student_id)
        if state is None:
            raise KeyError(f"no emotion_state for {student_id}")
        return state

    def last_decay_date(self, student_id: UUID) -> date | None:
        return self._last_decay_date.get(student_id)

    def mark_decayed(self, student_id: UUID, on_date: date) -> None:
        self._last_decay_date[student_id] = on_date
