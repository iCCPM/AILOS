"""Immutable MasterySnapshot factory — never mutate prior snapshots."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from ailos_domain.forgetting.models import ALGORITHM_FSRS
from ailos_domain.mastery.blend import BLEND_FORMULA_VERSION
from ailos_domain.mastery.models import TWIN_VERSION_P1, BktSkillState, MasterySnapshot


def take_snapshot(
    state: BktSkillState,
    *,
    taken_at: datetime | None = None,
    snapshot_id: UUID | None = None,
    twin_version: str = TWIN_VERSION_P1,
    # Optional FSRS merge (TP-08 card); defaults keep schema columns present.
    retrievability: float = 0.0,
    stability_days: float | None = None,
    difficulty: float | None = None,
    fsrs_due_at: datetime | None = None,
    last_rating: int | None = None,
    algorithm_fsrs: str = ALGORITHM_FSRS,
    blend_formula_version: str = BLEND_FORMULA_VERSION,
) -> MasterySnapshot:
    """Create a new immutable snapshot from current BKT state (+ optional FSRS fields).

    AC T-M1 / TP-10: ``blend_formula_version`` is always recorded on the snapshot.
    """
    at = taken_at if taken_at is not None else state.updated_at
    if at.tzinfo is None:
        raise ValueError("taken_at must be timezone-aware")
    return MasterySnapshot(
        snapshot_id=snapshot_id or uuid4(),
        taken_at=at,
        twin_version=twin_version,
        student_id=state.key.student_id,
        knowledge_point_id=state.key.knowledge_point_id,
        grain=state.key.grain,
        p_know=state.p_know,
        p_init=state.params.p_init,
        p_learn=state.params.p_learn,
        p_slip=state.params.p_slip,
        p_guess=state.params.p_guess,
        algorithm_bkt=state.algorithm_bkt,
        retrievability=retrievability,
        stability_days=stability_days,
        difficulty=difficulty,
        fsrs_due_at=fsrs_due_at,
        last_rating=last_rating,
        algorithm_fsrs=algorithm_fsrs,
        transfer_readiness=state.transfer_readiness,
        confidence_of_estimate=state.confidence_of_estimate,
        last_event_id=state.last_event_id,
        observation_count=state.observation_count,
        blend_formula_version=blend_formula_version,
    )
