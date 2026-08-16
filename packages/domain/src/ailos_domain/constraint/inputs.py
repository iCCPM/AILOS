"""Constraint Engine inputs — Twin-derived observations (no LLM)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ForgettingSignal:
    """FSRS-derived forgetting observation for one KP (reads TP-08 fields)."""

    knowledge_point_id: str
    retrievability: float
    due: bool
    fsrs_due_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class SkillGapSignal:
    """Competency below target Bloom on a KP (reads TP-05 mastery_competency)."""

    knowledge_point_id: str
    skill_id: str
    bloom_level: str
    value: float
    target_floor: float = 0.5


@dataclass(frozen=True, slots=True)
class AttentionSignal:
    abandon_rate: float = 0.0
    short_session_rate: float = 0.0


@dataclass(frozen=True, slots=True)
class MotivationSignal:
    chain_skip_rate: float = 0.0
    easy_only_rate: float = 0.0


@dataclass(frozen=True, slots=True)
class ConstraintTwinInput:
    """Deterministic Twin slice consumed by ConstraintEngine.identify.

    Forbidden: any LLM / proposal text field that could alter Score.
    """

    student_id: UUID
    twin_version: str
    as_of: datetime
    # None / inactive → Goal Constraint path (§4).
    goal_id: UUID | None
    goal_domain_ids: tuple[str, ...]
    display_mastery: Mapping[str, float]
    exam_date: date | None = None
    horizon_days: float = 90.0
    forgetting: tuple[ForgettingSignal, ...] = ()
    skill_gaps: tuple[SkillGapSignal, ...] = ()
    available_minutes: float = 0.0
    chain_demand_minutes: float | None = None  # if None, derived from chain weights
    attention: AttentionSignal = field(default_factory=AttentionSignal)
    motivation: MotivationSignal = field(default_factory=MotivationSignal)
    exam_id: str | None = None
    exam_weight_by_kp: Mapping[str, float] = field(default_factory=dict)
    # Optional: already-built chain from TP-13 (never rebuilt here if provided).
    prebuilt_chain_node_ids: tuple[str, ...] | None = None
    forgetting_red_ids: frozenset[str] = field(default_factory=frozenset)
    mastery_threshold: float = 0.8
