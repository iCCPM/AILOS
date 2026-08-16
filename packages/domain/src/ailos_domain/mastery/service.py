"""BKT mastery service — L4 attachment + committed-Evidence gate (T-P3 / T-M1 / R-L4-01)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from ailos_domain.evidence.mastery_gate import assert_may_update_mastery
from ailos_domain.evidence.models import Evidence
from ailos_domain.knowledge.grain import GrainResolutionError, resolve_attachment_grain
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.mastery.blend import (
    confidence_from_observations,
    transfer_readiness_after_transfer_correct,
)
from ailos_domain.mastery.engine import bkt_update
from ailos_domain.mastery.models import (
    ALGORITHM_BKT,
    DEFAULT_BKT_PARAMS,
    BktParams,
    BktSkillKey,
    BktSkillState,
    MasterySnapshot,
)
from ailos_domain.mastery.snapshot import take_snapshot


class MasteryServiceError(ValueError):
    """Invalid BKT attachment, observation, or evidence binding."""


def initial_state(
    *,
    student_id: UUID,
    knowledge_point_id: str,
    graph: KnowledgeGraph,
    params: BktParams = DEFAULT_BKT_PARAMS,
    updated_at: datetime | None = None,
) -> BktSkillState:
    try:
        grain = resolve_attachment_grain(graph, knowledge_point_id)
    except GrainResolutionError as exc:
        raise MasteryServiceError(str(exc)) from exc
    at = updated_at or datetime.now(UTC)
    if at.tzinfo is None:
        raise MasteryServiceError("updated_at must be timezone-aware")
    return BktSkillState(
        key=BktSkillKey(
            student_id=student_id,
            knowledge_point_id=knowledge_point_id,
            grain=grain,
        ),
        p_know=params.p_init,
        params=params,
        algorithm_bkt=ALGORITHM_BKT,
        observation_count=0,
        confidence_of_estimate=confidence_from_observations(0),
        transfer_readiness=0.0,
        updated_at=at,
        last_event_id=None,
    )


def observation_from_evidence(evidence: Evidence) -> bool:
    """Map Evidence polarity → BKT binary observation. Not LLM; not accuracy%.

    ``+`` → correct, ``-`` → incorrect. Neutral / zero-weight types refused.
    """
    if evidence.weight == 0.0 or evidence.type == "TimeOnTask" or evidence.polarity == "0":
        raise MasteryServiceError(
            "zero-weight / neutral evidence must not update BKT "
            f"(type={evidence.type!r} polarity={evidence.polarity!r})"
        )
    if evidence.polarity == "+":
        return True
    if evidence.polarity == "-":
        return False
    raise MasteryServiceError(f"unknown polarity {evidence.polarity!r}")


def apply_observation_from_evidence(
    *,
    evidence: Evidence,
    graph: KnowledgeGraph,
    state: BktSkillState | None = None,
    knowledge_point_id: str | None = None,
    updated_at: datetime | None = None,
    take_immutable_snapshot: bool = True,
) -> tuple[BktSkillState, MasterySnapshot | None]:
    """Advance BKT only from committed Evidence (TP-07 gate). Returns new state + snapshot."""
    assert_may_update_mastery(evidence)

    kp_id = knowledge_point_id or _pick_kp(evidence, state)
    if kp_id not in evidence.knowledge_point_ids:
        raise MasteryServiceError(
            f"knowledge_point_id {kp_id!r} not bound on evidence {evidence.evidence_id}"
        )

    if state is None:
        state = initial_state(
            student_id=evidence.student_id,
            knowledge_point_id=kp_id,
            graph=graph,
            updated_at=evidence.created_at,
        )
    else:
        if state.key.student_id != evidence.student_id:
            raise MasteryServiceError("evidence.student_id mismatch with BKT state")
        if state.key.knowledge_point_id != kp_id:
            raise MasteryServiceError("knowledge_point_id mismatch with BKT state")
        try:
            expected = resolve_attachment_grain(graph, kp_id)
        except GrainResolutionError as exc:
            raise MasteryServiceError(str(exc)) from exc
        if state.key.grain != expected:
            raise MasteryServiceError(
                f"grain mismatch: state={state.key.grain!r} expected={expected!r} "
                "(silent grain change forbidden)"
            )

    correct = observation_from_evidence(evidence)
    at = updated_at or evidence.created_at
    if at.tzinfo is None:
        raise MasteryServiceError("updated_at must be timezone-aware")

    new_p = bkt_update(state.p_know, observed_correct=correct, params=state.params)
    new_count = state.observation_count + 1
    transfer = state.transfer_readiness
    if evidence.type == "TransferCorrect":
        # Continuous readiness — constants pinned in mastery-blend:v1.
        transfer = transfer_readiness_after_transfer_correct(
            transfer, observation_count=new_count
        )

    # Prefer an event id from Evidence for audit trail.
    last_event = evidence.event_ids[0] if evidence.event_ids else None
    updated = BktSkillState(
        key=state.key,
        p_know=new_p,
        params=state.params,
        algorithm_bkt=ALGORITHM_BKT,
        observation_count=new_count,
        confidence_of_estimate=confidence_from_observations(new_count),
        transfer_readiness=transfer,
        updated_at=at,
        last_event_id=last_event,
    )
    snap = take_snapshot(updated, taken_at=at) if take_immutable_snapshot else None
    return updated, snap


def on_task_completed(state: BktSkillState) -> BktSkillState:
    """AC T-P3: TaskCompleted without Evidence must not change Mastery.

    Explicit no-op — callers must not invent observations from completion alone.
    """
    return state


def _pick_kp(evidence: Evidence, state: BktSkillState | None) -> str:
    if state is not None:
        return state.key.knowledge_point_id
    if len(evidence.knowledge_point_ids) != 1:
        raise MasteryServiceError(
            "knowledge_point_id required when evidence binds multiple KPs"
        )
    return evidence.knowledge_point_ids[0]
