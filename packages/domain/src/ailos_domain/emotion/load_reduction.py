"""Planning load-reduction from EmotionState (Twin v2) — hooks TP-13 CCPM.

anxiety/frustration ≥ 0.7 → shorten sessions, prefer Recall/Rest, ban hard L4
ChainLearn. Does **not** change school/recall priority semantics. No gamification.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ailos_domain.emotion.models import (
    HARD_L4_DIFFICULTY,
    LOAD_REDUCTION_SESSION_SCALE,
    PLANNING_LOAD_THRESHOLD,
    EmotionState,
)
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import KnowledgePoint


@dataclass(frozen=True, slots=True)
class LoadReductionPolicy:
    """Derived planning knobs — never alters Drum / school priority."""

    active: bool
    reasons: tuple[str, ...]
    session_scale: float
    prefer_recall_rest: bool
    ban_hard_l4_chain_learn: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "active": self.active,
            "reasons": list(self.reasons),
            "session_scale": self.session_scale,
            "prefer_recall_rest": self.prefer_recall_rest,
            "ban_hard_l4_chain_learn": self.ban_hard_l4_chain_learn,
        }


def evaluate_load_reduction(
    emotion: EmotionState | None,
    *,
    anxiety_threshold: float = PLANNING_LOAD_THRESHOLD,
    frustration_threshold: float = PLANNING_LOAD_THRESHOLD,
    session_scale: float = LOAD_REDUCTION_SESSION_SCALE,
) -> LoadReductionPolicy:
    """AC: anxiety (or frustration) over threshold → load reduction."""
    if emotion is None:
        return LoadReductionPolicy(
            active=False,
            reasons=(),
            session_scale=1.0,
            prefer_recall_rest=False,
            ban_hard_l4_chain_learn=False,
        )
    reasons: list[str] = []
    if emotion.anxiety >= anxiety_threshold:
        reasons.append(f"anxiety>={anxiety_threshold}")
    if emotion.frustration >= frustration_threshold:
        reasons.append(f"frustration>={frustration_threshold}")
    active = bool(reasons)
    return LoadReductionPolicy(
        active=active,
        reasons=tuple(reasons),
        session_scale=session_scale if active else 1.0,
        prefer_recall_rest=active,
        ban_hard_l4_chain_learn=active,
    )


def hard_l4_ids_from_graph(
    graph: KnowledgeGraph,
    node_ids: Sequence[str],
    *,
    difficulty_floor: float = HARD_L4_DIFFICULTY,
) -> frozenset[str]:
    """L4 nodes at/above difficulty floor — banned for ChainLearn under load reduction."""
    hard: set[str] = set()
    for nid in node_ids:
        node = graph.get_node(nid)
        if node is None:
            continue
        if int(node.level) != 4:
            continue
        if float(node.difficulty) >= difficulty_floor:
            hard.add(nid)
    return frozenset(hard)


def hard_l4_ids_from_points(
    points: Mapping[str, KnowledgePoint] | Sequence[KnowledgePoint],
    *,
    difficulty_floor: float = HARD_L4_DIFFICULTY,
) -> frozenset[str]:
    items = points.values() if isinstance(points, Mapping) else points
    hard: set[str] = set()
    for node in items:
        if int(node.level) != 4:
            continue
        if float(node.difficulty) >= difficulty_floor:
            hard.add(node.id)
    return frozenset(hard)


def scale_minutes(minutes: int, scale: float) -> int:
    if scale >= 0.999:
        return max(1, int(minutes))
    return max(1, int(round(float(minutes) * float(scale))))
