"""Mastery read model — blend display + L2 rollup (T-M1 / OD-MASTERY-BLEND).

Read-only: never steps BKT/FSRS; never writes display_mastery into storage truth.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import EdgeType
from ailos_domain.mastery.blend import (
    BLEND_FORMULA_VERSION,
    L2_ROLLUP_METHOD,
    assert_no_forbidden_display_keys,
    display_mastery,
    evidence_insufficient,
)
from ailos_domain.mastery.models import MasterySnapshot


@dataclass(frozen=True, slots=True)
class MasteryReadView:
    """Leaf (L4 or l2_fallback) read view — field names align with contracts MasteryState."""

    student_id: UUID
    knowledge_point_id: str
    p_know: float
    p_init: float
    p_learn: float
    p_slip: float
    p_guess: float
    retrievability: float
    stability_days: float | None
    difficulty: float | None
    fsrs_due_at: datetime | None
    last_rating: int | None
    transfer_readiness: float
    confidence_of_estimate: float
    grain: str
    algorithm_bkt: str
    algorithm_fsrs: str
    updated_at: datetime
    last_event_id: UUID | None
    # TP-10 display overlay (not SCHEMA write-columns / not BKT input)
    display_mastery: float
    observation_count: int
    blend_formula_version: str
    evidence_insufficient: bool

    def to_contract_dict(self) -> dict[str, Any]:
        """Shape matches packages/contracts MasteryState (incl. TP-10 display fields)."""
        payload = {
            "student_id": str(self.student_id),
            "knowledge_point_id": self.knowledge_point_id,
            "p_know": self.p_know,
            "p_init": self.p_init,
            "p_learn": self.p_learn,
            "p_slip": self.p_slip,
            "p_guess": self.p_guess,
            "retrievability": self.retrievability,
            "stability_days": (
                self.stability_days if self.stability_days is not None else 0.0
            ),
            "difficulty": self.difficulty if self.difficulty is not None else 0.0,
            "fsrs_due_at": self.fsrs_due_at.isoformat() if self.fsrs_due_at else None,
            "last_rating": self.last_rating,
            "transfer_readiness": self.transfer_readiness,
            "confidence_of_estimate": self.confidence_of_estimate,
            "grain": self.grain,
            "algorithm_bkt": self.algorithm_bkt,
            "algorithm_fsrs": self.algorithm_fsrs,
            "updated_at": self.updated_at.isoformat(),
            "last_event_id": str(self.last_event_id) if self.last_event_id else "",
            "display_mastery": self.display_mastery,
            "observation_count": self.observation_count,
            "blend_formula_version": self.blend_formula_version,
            "evidence_insufficient": self.evidence_insufficient,
        }
        assert_no_forbidden_display_keys(payload)
        return payload


@dataclass(frozen=True, slots=True)
class MasteryL2RollupView:
    """L2 topic rollup — read-only mean of leaf display_mastery. Not steppable."""

    student_id: UUID
    knowledge_point_id: str
    display_mastery: float
    observation_count: int
    evidence_insufficient: bool
    blend_formula_version: str
    rollup_method: str
    leaf_knowledge_point_ids: tuple[str, ...]

    def to_contract_dict(self) -> dict[str, Any]:
        payload = {
            "student_id": str(self.student_id),
            "knowledge_point_id": self.knowledge_point_id,
            "display_mastery": self.display_mastery,
            "observation_count": self.observation_count,
            "evidence_insufficient": self.evidence_insufficient,
            "blend_formula_version": self.blend_formula_version,
            "rollup_method": self.rollup_method,
            "leaf_knowledge_point_ids": list(self.leaf_knowledge_point_ids),
        }
        assert_no_forbidden_display_keys(payload)
        return payload


def read_view_from_snapshot(snapshot: MasterySnapshot) -> MasteryReadView:
    """Project immutable snapshot → leaf read view (pins blend version)."""
    if snapshot.blend_formula_version != BLEND_FORMULA_VERSION:
        raise ValueError(
            f"snapshot blend_formula_version={snapshot.blend_formula_version!r} "
            f"!= pinned {BLEND_FORMULA_VERSION!r}"
        )
    dm = display_mastery(
        p_know=snapshot.p_know,
        retrievability=snapshot.retrievability,
        transfer_readiness=snapshot.transfer_readiness,
    )
    return MasteryReadView(
        student_id=snapshot.student_id,
        knowledge_point_id=snapshot.knowledge_point_id,
        p_know=snapshot.p_know,
        p_init=snapshot.p_init,
        p_learn=snapshot.p_learn,
        p_slip=snapshot.p_slip,
        p_guess=snapshot.p_guess,
        retrievability=snapshot.retrievability,
        stability_days=snapshot.stability_days,
        difficulty=snapshot.difficulty,
        fsrs_due_at=snapshot.fsrs_due_at,
        last_rating=snapshot.last_rating,
        transfer_readiness=snapshot.transfer_readiness,
        confidence_of_estimate=snapshot.confidence_of_estimate,
        grain=snapshot.grain,
        algorithm_bkt=snapshot.algorithm_bkt,
        algorithm_fsrs=snapshot.algorithm_fsrs,
        updated_at=snapshot.taken_at,
        last_event_id=snapshot.last_event_id,
        display_mastery=dm,
        observation_count=snapshot.observation_count,
        blend_formula_version=snapshot.blend_formula_version,
        evidence_insufficient=evidence_insufficient(snapshot.observation_count),
    )


def leaf_ids_for_l2(graph: KnowledgeGraph, l2_id: str) -> tuple[str, ...]:
    """Leaves for L2 rollup: L4 descendants via Contains/Derived, else the L2 itself.

    When the L2 has no L4 children it is an ``l2_fallback`` attachment leaf
    (same口径 as resolve_attachment_grain).
    """
    node = graph.require_node(l2_id)
    if node.level != 2:
        raise ValueError(f"L2 rollup requires level=2, got level={node.level} id={l2_id}")
    leaves = _collect_l4_under(graph, l2_id)
    if leaves:
        return tuple(sorted(leaves))
    return (l2_id,)


def rollup_l2(
    *,
    graph: KnowledgeGraph,
    l2_id: str,
    student_id: UUID,
    leaf_views: Sequence[MasteryReadView] | Mapping[str, MasteryReadView],
) -> MasteryL2RollupView:
    """Aggregate leaf read views under an L2. Output is display-only."""
    leaf_ids = leaf_ids_for_l2(graph, l2_id)
    by_id: Mapping[str, MasteryReadView]
    if isinstance(leaf_views, Mapping):
        by_id = leaf_views
    else:
        by_id = {v.knowledge_point_id: v for v in leaf_views}

    selected: list[MasteryReadView] = []
    for lid in leaf_ids:
        view = by_id.get(lid)
        if view is None:
            raise ValueError(f"missing leaf read view for {lid!r} under {l2_id!r}")
        if view.student_id != student_id:
            raise ValueError("student_id mismatch in leaf views")
        selected.append(view)

    # L2_ROLLUP_METHOD = mean_of_leaf_display_mastery (see blend.py comment).
    mean_dm = sum(v.display_mastery for v in selected) / float(len(selected))
    total_obs = sum(v.observation_count for v in selected)
    return MasteryL2RollupView(
        student_id=student_id,
        knowledge_point_id=l2_id,
        display_mastery=mean_dm,
        observation_count=total_obs,
        evidence_insufficient=evidence_insufficient(total_obs),
        blend_formula_version=BLEND_FORMULA_VERSION,
        rollup_method=L2_ROLLUP_METHOD,
        leaf_knowledge_point_ids=leaf_ids,
    )


def _collect_l4_under(graph: KnowledgeGraph, root_id: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    stack = [root_id]
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        for edge in graph.edges():
            if edge.from_id != current:
                continue
            if edge.type not in (EdgeType.CONTAINS.value, EdgeType.DERIVED.value):
                continue
            child = graph.require_node(edge.to_id)
            if child.level == 4:
                found.append(child.id)
            elif child.level in (2, 3):
                stack.append(child.id)
    return found
