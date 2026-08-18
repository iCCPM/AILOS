"""Constraint Engine — identify Drum (CONSTRAINT_MODEL §4 / §7).

AI may explain Score; this module has no LLM input path
(DETERMINISTIC_AI_BOUNDARY §1.1).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ailos_domain.constraint.generators import (
    generate_all_subject_constraints,
    generate_goal_missing,
)
from ailos_domain.constraint.inputs import ConstraintTwinInput
from ailos_domain.constraint.models import (
    ALGORITHM_VERSION,
    SUBJECT_CONSTRAINT_TYPES,
    ConstraintInstance,
    ConstraintSnapshot,
    ConstraintType,
    NextActionHint,
)
from ailos_domain.constraint.scoring import select_drum
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import EventStore
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.planning.chain import build_critical_chain
from ailos_domain.planning.models import CriticalLearningChain

# EVENT_MODEL §1 — do not invent names.
EVENT_CONSTRAINT_RECALCULATED = "ConstraintRecalculated"
PRODUCER = "constraint.engine"


@dataclass
class ConstraintRegistry:
    """In-memory Constraint Layer snapshots (Derived State)."""

    _by_student: dict[UUID, ConstraintSnapshot] = field(default_factory=dict)

    def put(self, snapshot: ConstraintSnapshot) -> None:
        self._by_student[snapshot.student_id] = snapshot

    def get(self, student_id: UUID) -> ConstraintSnapshot | None:
        return self._by_student.get(student_id)


@dataclass(frozen=True, slots=True)
class IdentifyResult:
    snapshot: ConstraintSnapshot
    chain: CriticalLearningChain | None
    event: EventEnvelope


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _next_action_for(drum: ConstraintInstance | None) -> NextActionHint | None:
    if drum is None:
        return None
    if drum.type == ConstraintType.GOAL:
        return NextActionHint(
            action="set_goal",
            rationale="无 Active Goal — 设定目标（subject ∈ enabled_subjects）后再进入学习主路径",
            target_ref=None,
        )
    if drum.type == ConstraintType.ATTENTION:
        return NextActionHint(
            action="rest",
            rationale="Attention 为 Drum — Next Action 可以是休息（休息不是失败）",
            target_ref=drum.target_ref,
        )
    if drum.type == ConstraintType.FORGETTING:
        return NextActionHint(
            action="recall",
            rationale="Forgetting 为 Drum — 先 Recall，禁止排关键链 New",
            target_ref=drum.target_ref,
        )
    if drum.type == ConstraintType.TIME:
        return NextActionHint(
            action="elevate",
            rationale="Time 为 Drum — Elevate 仅加时间/缩 Goal/降缓冲（降缓冲须记风险）",
            target_ref=drum.target_ref,
        )
    return NextActionHint(
        action="exploit",
        rationale=f"Exploit Drum ({drum.type.value}) before non-constraint work",
        target_ref=drum.target_ref,
    )


def mark_drum(
    instances: list[ConstraintInstance],
    drum_id: str | None,
) -> tuple[ConstraintInstance, ...]:
    marked = [inst.with_drum(inst.constraint_id == drum_id) for inst in instances]
    return tuple(marked)


def count_drums(instances: tuple[ConstraintInstance, ...] | list[ConstraintInstance]) -> int:
    return sum(1 for c in instances if c.is_drum)


class ConstraintEngine:
    """Deterministic Constraint Engine — pure scoring; events via TP-03 envelope."""

    def __init__(
        self,
        store: EventStore,
        *,
        registry: ConstraintRegistry | None = None,
    ) -> None:
        self.store = store
        self.registry = registry or ConstraintRegistry()

    def identify(
        self,
        twin: ConstraintTwinInput,
        *,
        graph: KnowledgeGraph,
        chain: CriticalLearningChain | None = None,
    ) -> IdentifyResult:
        """CONSTRAINT_MODEL §4 / §7: build-or-reuse chain → score → Drum → event.

        ``chain`` must come from TP-13 ``build_critical_chain`` when provided —
        this engine never reimplements chain construction for callers that pass it.
        When ``chain`` is None and an Active Goal exists, the engine calls
        ``build_critical_chain`` once (reuse of TP-13 API, not a fork).
        """
        # §4 — no Active Goal: Goal Constraint only; no subject Drum / no刷题.
        if twin.goal_id is None or not twin.goal_domain_ids:
            goal_inst = generate_goal_missing(
                student_id=twin.student_id,
                twin_version=twin.twin_version,
                calculated_at=twin.as_of,
            )
            snapshot = ConstraintSnapshot(
                twin_version=twin.twin_version,
                student_id=twin.student_id,
                goal_id=None,
                calculated_at=twin.as_of,
                instances=(goal_inst,),
                drum_constraint_id=goal_inst.constraint_id,
                algorithm_version=ALGORITHM_VERSION,
                next_action=_next_action_for(goal_inst),
                chain_node_ids=(),
            )
            event = self._append(snapshot)
            self.registry.put(snapshot)
            return IdentifyResult(snapshot=snapshot, chain=None, event=event)

        resolved_chain = chain
        if resolved_chain is None:
            forgetting_red = set(twin.forgetting_red_ids)
            for sig in twin.forgetting:
                if sig.due:
                    forgetting_red.add(sig.knowledge_point_id)
            resolved_chain = build_critical_chain(
                graph,
                twin.goal_domain_ids,
                display_mastery=twin.display_mastery,
                forgetting_red_ids=frozenset(forgetting_red),
                mastery_threshold=twin.mastery_threshold,
            )

        raw = generate_all_subject_constraints(
            twin=twin,
            chain=resolved_chain,
            graph=graph,
        )
        drum_id = select_drum([(c.type, c.constraint_id, c.score) for c in raw])
        marked = mark_drum(raw, drum_id)
        drum = next((c for c in marked if c.is_drum), None)
        snapshot = ConstraintSnapshot(
            twin_version=twin.twin_version,
            student_id=twin.student_id,
            goal_id=twin.goal_id,
            calculated_at=twin.as_of,
            instances=marked,
            drum_constraint_id=drum_id,
            algorithm_version=ALGORITHM_VERSION,
            next_action=_next_action_for(drum),
            chain_node_ids=resolved_chain.node_ids,
        )
        event = self._append(snapshot)
        self.registry.put(snapshot)
        return IdentifyResult(snapshot=snapshot, chain=resolved_chain, event=event)

    def recalculate(
        self,
        twin: ConstraintTwinInput,
        *,
        graph: KnowledgeGraph,
        chain: CriticalLearningChain | None = None,
    ) -> IdentifyResult:
        """§1 Repeat: after Drum is broken, re-identify (no inertia)."""
        return self.identify(twin, graph=graph, chain=chain)

    def _append(self, snapshot: ConstraintSnapshot) -> EventEnvelope:
        event = EventEnvelope.create(
            event_type=EVENT_CONSTRAINT_RECALCULATED,
            student_id=snapshot.student_id,
            producer_context=PRODUCER,
            payload=snapshot.to_dict(),
            occurred_at=snapshot.calculated_at,
        )
        self.store.append(event)
        return event


def project_constraint_from_events(
    events: list[EventEnvelope] | tuple[EventEnvelope, ...],
) -> ConstraintSnapshot | None:
    """Rebuild latest ConstraintSnapshot from ConstraintRecalculated payloads."""
    latest: Mapping[str, Any] | None = None
    for event in events:
        if event.event_type == EVENT_CONSTRAINT_RECALCULATED:
            latest = event.payload
    if latest is None:
        return None
    instances = tuple(
        ConstraintInstance(
            constraint_id=str(row["constraint_id"]),
            student_id=UUID(str(row["student_id"])),
            goal_id=UUID(str(row["goal_id"])) if row.get("goal_id") else None,
            type=ConstraintType(str(row["type"])),
            target_ref=str(row["target_ref"]),
            impact=float(row["impact"]),
            urgency=float(row["urgency"]),
            risk=float(row["risk"]),
            goal_dependency=float(row["goal_dependency"]),
            score=float(row["score"]),
            is_drum=bool(row["is_drum"]),
            calculated_at=datetime.fromisoformat(
                str(row["calculated_at"]).replace("Z", "+00:00")
            ),
            twin_version=str(row["twin_version"]),
            algorithm_version=str(row["algorithm_version"]),
        )
        for row in latest.get("instances", [])
    )
    calculated_at = datetime.fromisoformat(
        str(latest["calculated_at"]).replace("Z", "+00:00")
    )
    next_raw = latest.get("next_action")
    next_action = None
    if isinstance(next_raw, Mapping):
        next_action = NextActionHint(
            action=str(next_raw["action"]),
            rationale=str(next_raw["rationale"]),
            target_ref=str(next_raw["target_ref"]) if next_raw.get("target_ref") else None,
        )
    return ConstraintSnapshot(
        twin_version=str(latest["twin_version"]),
        student_id=UUID(str(latest["student_id"])),
        goal_id=UUID(str(latest["goal_id"])) if latest.get("goal_id") else None,
        calculated_at=calculated_at,
        instances=instances,
        drum_constraint_id=(
            str(latest["drum_constraint_id"])
            if latest.get("drum_constraint_id")
            else None
        ),
        algorithm_version=str(latest["algorithm_version"]),
        next_action=next_action,
        chain_node_ids=tuple(str(x) for x in latest.get("chain_node_ids", ())),
    )


def has_subject_drum(snapshot: ConstraintSnapshot) -> bool:
    drum = snapshot.drum
    return drum is not None and drum.type in SUBJECT_CONSTRAINT_TYPES
