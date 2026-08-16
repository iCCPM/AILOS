"""Pure scoring functions — CONSTRAINT_MODEL §3; DETERMINISTIC_AI_BOUNDARY §1.1.

Score = Impact × Urgency × Risk × GoalDependency
No LLM inputs. Factors clamped to [0, 1].
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime

from ailos_domain.constraint.models import (
    DEFAULT_HORIZON_DAYS,
    FORGETTING_DUE_URGENCY_FLOOR,
    OFF_CHAIN_GOAL_DEPENDENCY,
    ON_CHAIN_GOAL_DEPENDENCY,
    TIE_BREAK_RANK,
    ConstraintType,
)
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import KnowledgePoint
from ailos_domain.planning.models import CriticalLearningChain


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def constraint_score(
    impact: float,
    urgency: float,
    risk: float,
    goal_dependency: float,
) -> float:
    """CONSTRAINT_MODEL §3 multiplicative score."""
    return clamp01(
        clamp01(impact)
        * clamp01(urgency)
        * clamp01(risk)
        * clamp01(goal_dependency)
    )


def goal_dependency_for(
    target_ref: str,
    *,
    chain: CriticalLearningChain | None,
    graph: KnowledgeGraph | None = None,
) -> float:
    """On critical chain → 1.0; else ≤ 0.3 (MVP OFF_CHAIN_GOAL_DEPENDENCY=0.2)."""
    if chain is None:
        return OFF_CHAIN_GOAL_DEPENDENCY
    if target_ref in chain.node_ids:
        return ON_CHAIN_GOAL_DEPENDENCY
    if graph is not None and _ancestor_on_chain(target_ref, chain.node_ids, graph):
        return ON_CHAIN_GOAL_DEPENDENCY
    return OFF_CHAIN_GOAL_DEPENDENCY


def _ancestor_on_chain(
    node_id: str,
    chain_ids: Sequence[str],
    graph: KnowledgeGraph,
) -> bool:
    """L4 under an L2 chain node counts as on-path for Goal Dependency."""
    chain_set = set(chain_ids)
    current: str | None = node_id
    seen: set[str] = set()
    while current and current not in seen:
        if current in chain_set:
            return True
        seen.add(current)
        try:
            node = graph.require_node(current)
        except Exception:
            return False
        current = node.parent_id
    return False


def urgency_from_exam(
    *,
    as_of: date,
    exam_date: date | None,
    horizon_days: float = DEFAULT_HORIZON_DAYS,
    forgetting_due: bool = False,
) -> float:
    """Urgency = 1 - remaining_days / horizon_days; forgetting due → ≥ 0.7."""
    if exam_date is None:
        base = 0.0
    else:
        remaining = (exam_date - as_of).days
        if horizon_days <= 0:
            base = 1.0
        else:
            base = clamp01(1.0 - (remaining / horizon_days))
    if forgetting_due:
        return max(base, FORGETTING_DUE_URGENCY_FLOOR)
    return base


def mastery_gap(display_mastery: float) -> float:
    return clamp01(1.0 - float(display_mastery))


def _exam_weight(node: KnowledgePoint) -> float:
    if node.exam_weight is not None:
        return float(node.exam_weight)
    return float(node.importance) if node.importance > 0 else 1.0


def knowledge_impact(
    target_id: str,
    *,
    chain: CriticalLearningChain,
    graph: KnowledgeGraph,
    display_mastery: Mapping[str, float],
) -> float:
    """Impact = weighted mastery gaps of blocked chain nodes / chain length.

    Blocked = target ∪ chain successors that list target as a prerequisite ancestor
    on the path (MVP: nodes at or after target index on the ordered chain).
    """
    if not chain.node_ids:
        return 0.0
    try:
        idx = chain.node_ids.index(target_id)
        blocked = chain.node_ids[idx:]
    except ValueError:
        # Off-chain knowledge gap: single-node impact, still / chain length.
        blocked = (target_id,)

    total_w = 0.0
    weighted_gap = 0.0
    for nid in blocked:
        try:
            node = graph.require_node(nid)
            w = _exam_weight(node)
        except Exception:
            w = 1.0
        gap = mastery_gap(display_mastery.get(nid, 0.0))
        weighted_gap += w * gap
        total_w += w
    if total_w <= 0:
        return 0.0
    # Normalize by chain length as documented; weight ratio keeps relative tightness.
    return clamp01((weighted_gap / total_w) * (len(blocked) / len(chain.node_ids)))


def knowledge_risk(target_id: str, display_mastery: Mapping[str, float]) -> float:
    """MVP: 1 - display_mastery(target) as failure-pressure proxy."""
    return mastery_gap(display_mastery.get(target_id, 0.0))


def forgetting_impact(retrievability: float) -> float:
    """Retrieval gap drives forgetting impact."""
    return mastery_gap(retrievability)


def forgetting_risk(retrievability: float) -> float:
    return mastery_gap(retrievability)


def skill_impact(*, current_bloom_value: float, target_floor: float = 0.5) -> float:
    """Gap below target Bloom floor (Apply/Analyze insufficient)."""
    if current_bloom_value >= target_floor:
        return 0.0
    return clamp01((target_floor - current_bloom_value) / target_floor)


def time_impact(*, demand_minutes: float, available_minutes: float) -> float:
    if demand_minutes <= 0:
        return 0.0
    if available_minutes >= demand_minutes:
        return 0.0
    shortfall = demand_minutes - available_minutes
    return clamp01(shortfall / demand_minutes)


def time_risk(*, demand_minutes: float, available_minutes: float) -> float:
    """1 - predicted on-time probability; MVP linear in coverage."""
    if demand_minutes <= 0:
        return 0.0
    coverage = clamp01(available_minutes / demand_minutes)
    return clamp01(1.0 - coverage)


def attention_impact(*, abandon_rate: float, short_session_rate: float) -> float:
    return clamp01(0.6 * abandon_rate + 0.4 * short_session_rate)


def motivation_impact(*, chain_skip_rate: float, easy_only_rate: float) -> float:
    return clamp01(0.7 * chain_skip_rate + 0.3 * easy_only_rate)


def exam_impact(*, max_weight_shift: float) -> float:
    """Exam only reweights; impact reflects urgency concentration, not new KPs."""
    return clamp01(max_weight_shift)


def select_drum(
    instances: Sequence[tuple[ConstraintType, str, float]],
) -> str | None:
    """Drum = argmax Score; tie-break Exam > Time > Forgetting > Knowledge > …

    ``instances`` items: (type, constraint_id, score).
    """
    if not instances:
        return None
    best_id: str | None = None
    best_score = -1.0
    best_rank = 999
    for ctype, cid, score in instances:
        rank = TIE_BREAK_RANK.get(ctype, 99)
        if score > best_score or (score == best_score and rank < best_rank):
            best_score = score
            best_rank = rank
            best_id = cid
    return best_id


def as_of_date(moment: datetime) -> date:
    return moment.date() if moment.tzinfo else moment.replace(tzinfo=None).date()
