"""Generate 0..n ConstraintInstance candidates per type (CONSTRAINT_MODEL §7 step 2)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from ailos_domain.constraint.inputs import (
    AttentionSignal,
    ConstraintTwinInput,
    ForgettingSignal,
    MotivationSignal,
    SkillGapSignal,
)
from ailos_domain.constraint.models import (
    ALGORITHM_VERSION,
    ON_CHAIN_GOAL_DEPENDENCY,
    ConstraintInstance,
    ConstraintType,
)
from ailos_domain.constraint.scoring import (
    as_of_date,
    attention_impact,
    clamp01,
    constraint_score,
    exam_impact,
    forgetting_impact,
    forgetting_risk,
    goal_dependency_for,
    knowledge_impact,
    knowledge_risk,
    mastery_gap,
    motivation_impact,
    skill_impact,
    time_impact,
    time_risk,
    urgency_from_exam,
)
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.planning.models import CriticalLearningChain


def _cid(prefix: str, target_ref: str) -> str:
    safe = target_ref.replace(":", "-").replace("/", "-")
    return f"cstr-{prefix}-{safe}"


def _instance(
    *,
    constraint_id: str,
    student_id: UUID,
    goal_id: UUID | None,
    ctype: ConstraintType,
    target_ref: str,
    impact: float,
    urgency: float,
    risk: float,
    goal_dependency: float,
    calculated_at: datetime,
    twin_version: str,
) -> ConstraintInstance | None:
    impact_c = clamp01(impact)
    urgency_c = clamp01(urgency)
    risk_c = clamp01(risk)
    dep_c = clamp01(goal_dependency)
    score = constraint_score(impact_c, urgency_c, risk_c, dep_c)
    if score <= 0.0 and ctype != ConstraintType.GOAL:
        # Zero-score candidates are omitted (0 instances for that signal).
        return None
    return ConstraintInstance(
        constraint_id=constraint_id,
        student_id=student_id,
        goal_id=goal_id,
        type=ctype,
        target_ref=target_ref,
        impact=impact_c,
        urgency=urgency_c,
        risk=risk_c,
        goal_dependency=dep_c,
        score=score,
        is_drum=False,
        calculated_at=calculated_at,
        twin_version=twin_version,
        algorithm_version=ALGORITHM_VERSION,
    )


def generate_goal_missing(
    *,
    student_id: UUID,
    twin_version: str,
    calculated_at: datetime,
) -> ConstraintInstance:
    """§4: no Active Goal → Goal Constraint is the sole Drum."""
    return ConstraintInstance(
        constraint_id="cstr-goal-missing",
        student_id=student_id,
        goal_id=None,
        type=ConstraintType.GOAL,
        target_ref="missing_active_goal",
        impact=1.0,
        urgency=1.0,
        risk=1.0,
        goal_dependency=1.0,
        score=1.0,
        is_drum=True,
        calculated_at=calculated_at,
        twin_version=twin_version,
        algorithm_version=ALGORITHM_VERSION,
    )


def generate_knowledge(
    *,
    twin: ConstraintTwinInput,
    chain: CriticalLearningChain,
    graph: KnowledgeGraph,
) -> list[ConstraintInstance]:
    out: list[ConstraintInstance] = []
    as_of = as_of_date(twin.as_of)
    urgency = urgency_from_exam(
        as_of=as_of,
        exam_date=twin.exam_date,
        horizon_days=twin.horizon_days,
    )
    # Candidates: unresolved chain nodes + optional high-gap off-chain refs
    # already present in display_mastery but not on chain (for Dep test).
    candidates = set(chain.unresolved_ids) | set(chain.node_ids)
    for nid, mastery in twin.display_mastery.items():
        if mastery_gap(mastery) >= 0.5 and nid not in candidates:
            # Off-chain high gap may still be scored (must lose via Dep).
            candidates.add(nid)
    for nid in sorted(candidates):
        impact = knowledge_impact(
            nid,
            chain=chain,
            graph=graph,
            display_mastery=twin.display_mastery,
        )
        risk = knowledge_risk(nid, twin.display_mastery)
        dep = goal_dependency_for(nid, chain=chain, graph=graph)
        inst = _instance(
            constraint_id=_cid("knowledge", nid),
            student_id=twin.student_id,
            goal_id=twin.goal_id,
            ctype=ConstraintType.KNOWLEDGE,
            target_ref=nid,
            impact=impact,
            urgency=urgency,
            risk=risk,
            goal_dependency=dep,
            calculated_at=twin.as_of,
            twin_version=twin.twin_version,
        )
        if inst is not None:
            out.append(inst)
    return out


def generate_skill(
    *,
    twin: ConstraintTwinInput,
    chain: CriticalLearningChain,
    graph: KnowledgeGraph,
    gaps: Sequence[SkillGapSignal],
) -> list[ConstraintInstance]:
    out: list[ConstraintInstance] = []
    as_of = as_of_date(twin.as_of)
    urgency = urgency_from_exam(
        as_of=as_of,
        exam_date=twin.exam_date,
        horizon_days=twin.horizon_days,
    )
    for gap in gaps:
        impact = skill_impact(
            current_bloom_value=gap.value,
            target_floor=gap.target_floor,
        )
        if impact <= 0.0:
            continue
        risk = clamp01(1.0 - gap.value)
        dep = goal_dependency_for(gap.knowledge_point_id, chain=chain, graph=graph)
        ref = f"{gap.knowledge_point_id}:{gap.skill_id}:{gap.bloom_level}"
        inst = _instance(
            constraint_id=_cid("skill", ref),
            student_id=twin.student_id,
            goal_id=twin.goal_id,
            ctype=ConstraintType.SKILL,
            target_ref=ref,
            impact=impact,
            urgency=urgency,
            risk=risk,
            goal_dependency=dep,
            calculated_at=twin.as_of,
            twin_version=twin.twin_version,
        )
        if inst is not None:
            out.append(inst)
    return out


def generate_forgetting(
    *,
    twin: ConstraintTwinInput,
    chain: CriticalLearningChain,
    graph: KnowledgeGraph,
    signals: Sequence[ForgettingSignal],
) -> list[ConstraintInstance]:
    out: list[ConstraintInstance] = []
    as_of = as_of_date(twin.as_of)
    for sig in signals:
        if not sig.due and sig.retrievability >= 0.5:
            continue
        impact = forgetting_impact(sig.retrievability)
        urgency = urgency_from_exam(
            as_of=as_of,
            exam_date=twin.exam_date,
            horizon_days=twin.horizon_days,
            forgetting_due=sig.due,
        )
        risk = forgetting_risk(sig.retrievability)
        dep = goal_dependency_for(sig.knowledge_point_id, chain=chain, graph=graph)
        inst = _instance(
            constraint_id=_cid("forgetting", sig.knowledge_point_id),
            student_id=twin.student_id,
            goal_id=twin.goal_id,
            ctype=ConstraintType.FORGETTING,
            target_ref=sig.knowledge_point_id,
            impact=impact,
            urgency=urgency,
            risk=risk,
            goal_dependency=dep,
            calculated_at=twin.as_of,
            twin_version=twin.twin_version,
        )
        if inst is not None:
            out.append(inst)
    return out


def generate_time(
    *,
    twin: ConstraintTwinInput,
    chain: CriticalLearningChain,
) -> list[ConstraintInstance]:
    demand = twin.chain_demand_minutes
    if demand is None:
        # Chain weights are learning-time×gap×exam; use sum as demand proxy (minutes).
        demand = float(sum(chain.weights)) if chain.weights else 0.0
    impact = time_impact(
        demand_minutes=demand,
        available_minutes=twin.available_minutes,
    )
    if impact <= 0.0:
        return []
    as_of = as_of_date(twin.as_of)
    urgency = urgency_from_exam(
        as_of=as_of,
        exam_date=twin.exam_date,
        horizon_days=twin.horizon_days,
    )
    risk = time_risk(
        demand_minutes=demand,
        available_minutes=twin.available_minutes,
    )
    inst = _instance(
        constraint_id=_cid("time", "available_window"),
        student_id=twin.student_id,
        goal_id=twin.goal_id,
        ctype=ConstraintType.TIME,
        target_ref="available_window",
        impact=impact,
        urgency=max(urgency, 0.5),  # time shortage is inherently urgent
        risk=risk,
        goal_dependency=ON_CHAIN_GOAL_DEPENDENCY,
        calculated_at=twin.as_of,
        twin_version=twin.twin_version,
    )
    return [inst] if inst is not None else []


def generate_attention(
    *,
    twin: ConstraintTwinInput,
    signal: AttentionSignal,
) -> list[ConstraintInstance]:
    impact = attention_impact(
        abandon_rate=signal.abandon_rate,
        short_session_rate=signal.short_session_rate,
    )
    if impact <= 0.0:
        return []
    as_of = as_of_date(twin.as_of)
    urgency = urgency_from_exam(
        as_of=as_of,
        exam_date=twin.exam_date,
        horizon_days=twin.horizon_days,
    )
    risk = clamp01(impact)
    inst = _instance(
        constraint_id=_cid("attention", "session_load"),
        student_id=twin.student_id,
        goal_id=twin.goal_id,
        ctype=ConstraintType.ATTENTION,
        target_ref="session_load",
        impact=impact,
        urgency=urgency,
        risk=risk,
        goal_dependency=1.0,
        calculated_at=twin.as_of,
        twin_version=twin.twin_version,
    )
    return [inst] if inst is not None else []


def generate_motivation(
    *,
    twin: ConstraintTwinInput,
    signal: MotivationSignal,
) -> list[ConstraintInstance]:
    impact = motivation_impact(
        chain_skip_rate=signal.chain_skip_rate,
        easy_only_rate=signal.easy_only_rate,
    )
    if impact <= 0.0:
        return []
    as_of = as_of_date(twin.as_of)
    urgency = urgency_from_exam(
        as_of=as_of,
        exam_date=twin.exam_date,
        horizon_days=twin.horizon_days,
    )
    risk = clamp01(impact)
    inst = _instance(
        constraint_id=_cid("motivation", "engagement"),
        student_id=twin.student_id,
        goal_id=twin.goal_id,
        ctype=ConstraintType.MOTIVATION,
        target_ref="engagement",
        impact=impact,
        urgency=urgency,
        risk=risk,
        goal_dependency=1.0,
        calculated_at=twin.as_of,
        twin_version=twin.twin_version,
    )
    return [inst] if inst is not None else []


def generate_exam(
    *,
    twin: ConstraintTwinInput,
    chain: CriticalLearningChain,
    graph: KnowledgeGraph,
) -> list[ConstraintInstance]:
    """Exam Constraint only changes weights — never invents knowledge points (§6.5)."""
    if twin.exam_date is None:
        return []
    as_of = as_of_date(twin.as_of)
    remaining = (twin.exam_date - as_of).days
    if remaining > twin.horizon_days:
        return []
    # Weight shift = max relative exam_weight among chain nodes (reweight signal).
    shifts: list[float] = []
    for nid in chain.node_ids:
        if nid in twin.exam_weight_by_kp:
            shifts.append(float(twin.exam_weight_by_kp[nid]))
        else:
            try:
                node = graph.require_node(nid)
                w = float(node.exam_weight) if node.exam_weight is not None else 0.0
                shifts.append(w)
            except Exception:
                shifts.append(0.0)
    max_shift = max(shifts) if shifts else 0.0
    impact = exam_impact(max_weight_shift=max_shift)
    urgency = urgency_from_exam(
        as_of=as_of,
        exam_date=twin.exam_date,
        horizon_days=twin.horizon_days,
    )
    risk = clamp01(urgency * 0.5 + impact * 0.5)
    exam_ref = twin.exam_id or f"exam:{twin.exam_date.isoformat()}"
    # Exam target_ref must never be a knowledge-point id (§6.5).
    if graph.get_node(exam_ref) is not None:
        exam_ref = f"exam:{twin.exam_date.isoformat()}"
    inst = _instance(
        constraint_id=_cid("exam", exam_ref),
        student_id=twin.student_id,
        goal_id=twin.goal_id,
        ctype=ConstraintType.EXAM,
        target_ref=exam_ref,
        impact=impact,
        urgency=urgency,
        risk=risk,
        goal_dependency=1.0,
        calculated_at=twin.as_of,
        twin_version=twin.twin_version,
    )
    return [inst] if inst is not None else []


def generate_all_subject_constraints(
    *,
    twin: ConstraintTwinInput,
    chain: CriticalLearningChain,
    graph: KnowledgeGraph,
) -> list[ConstraintInstance]:
    """CONSTRAINT_MODEL §7: seven types each contribute 0..n instances."""
    out: list[ConstraintInstance] = []
    out.extend(generate_knowledge(twin=twin, chain=chain, graph=graph))
    out.extend(
        generate_skill(twin=twin, chain=chain, graph=graph, gaps=twin.skill_gaps)
    )
    out.extend(
        generate_forgetting(twin=twin, chain=chain, graph=graph, signals=twin.forgetting)
    )
    out.extend(generate_time(twin=twin, chain=chain))
    out.extend(generate_attention(twin=twin, signal=twin.attention))
    out.extend(generate_motivation(twin=twin, signal=twin.motivation))
    out.extend(generate_exam(twin=twin, chain=chain, graph=graph))
    return out
