"""TP-10 gate close: BKT+FSRS+blend+L2 full-chain deterministic replay."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

import pytest

from ailos_domain.evidence import EvidencePipeline
from ailos_domain.events import EventEnvelope, InMemoryEventStore
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.forgetting import (
    ALGORITHM_FSRS,
    apply_review_from_evidence,
)
from ailos_domain.forgetting.models import FsrsMemoryState
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.mastery import (
    ALGORITHM_BKT,
    BLEND_FORMULA_VERSION,
    apply_observation_from_evidence,
    display_mastery,
    evidence_insufficient,
    initial_state,
    leaf_ids_for_l2,
    read_view_from_snapshot,
    rollup_l2,
    take_snapshot,
)
from ailos_domain.mastery.models import BktSkillState, MasterySnapshot

_NS = UUID("aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee")
_PRIMARY_KP = "ALG-QUAD-L4-formula"
# ≥4 committed Evidence; includes IndependentCorrect / Failure / TransferCorrect.
_EVIDENCE_TYPES = (
    "IndependentCorrect",
    "Failure",
    "IndependentCorrect",
    "TransferCorrect",
)
_BASE_DT = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)


def _uid(label: str) -> UUID:
    return uuid5(_NS, f"ailos-tp10-full-chain:{label}")


def _parse_due(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _snapshot_from_engines(
    *,
    bkt: BktSkillState,
    fsrs: FsrsMemoryState,
    step: int,
    taken_at: datetime,
) -> MasterySnapshot:
    fields = fsrs.to_mastery_fsrs_fields()
    return take_snapshot(
        bkt,
        taken_at=taken_at,
        snapshot_id=_uid(f"snap-{_PRIMARY_KP}-{step}"),
        retrievability=float(fields["retrievability"]),
        stability_days=fields["stability_days"],  # type: ignore[arg-type]
        difficulty=fields["difficulty"],  # type: ignore[arg-type]
        fsrs_due_at=_parse_due(fields["fsrs_due_at"]),
        last_rating=fields["last_rating"],  # type: ignore[arg-type]
        algorithm_fsrs=str(fields["algorithm_fsrs"]),
    )


def _sibling_views(
    *,
    graph: Any,
    primary_view: Any,
) -> dict[str, Any]:
    """Fill non-primary ALG-QUAD leaves with deterministic initial read views."""
    views: dict[str, Any] = {primary_view.knowledge_point_id: primary_view}
    for lid in leaf_ids_for_l2(graph, "ALG-QUAD"):
        if lid == _PRIMARY_KP:
            continue
        st = initial_state(
            student_id=STUDENT_A_ID,
            knowledge_point_id=lid,
            graph=graph,
            updated_at=_BASE_DT,
        )
        snap = take_snapshot(
            st,
            taken_at=_BASE_DT,
            snapshot_id=_uid(f"sibling-{lid}"),
            retrievability=0.0,
        )
        views[lid] = read_view_from_snapshot(snap)
    return views


def _run_full_chain() -> dict[str, Any]:
    """One deterministic BKT∥FSRS→Snapshot→blend→L2 rollup pass."""
    graph = load_sz_junior_math_graph()
    store = InMemoryEventStore()
    pipe = EvidencePipeline(store=store, graph=graph)

    bkt: BktSkillState | None = None
    fsrs: FsrsMemoryState | None = None
    snaps: list[MasterySnapshot] = []
    views: list[Any] = []
    insufficient_flags: list[bool] = []

    for i, etype in enumerate(_EVIDENCE_TYPES):
        occurred = _BASE_DT + timedelta(hours=i)
        event = EventEnvelope.create(
            event_type="QuestionAttempted",
            student_id=STUDENT_A_ID,
            producer_context="tp10-full-chain",
            payload={"i": i, "type": etype},
            event_id=_uid(f"evt-{i}"),
            occurred_at=occurred,
        )
        store.append(event)
        proposed = pipe.propose(
            student_id=STUDENT_A_ID,
            source_event_ids=[event.event_id],
            knowledge_point_ids=[_PRIMARY_KP],
            # FSRS card axis is recall (OD-FSRS-GRAIN); same Evidence drives BKT.
            competency="recall",
            evidence_type=etype,
            confidence=0.95,
            evidence_id=_uid(f"evd-{i}"),
            created_at=occurred,
        )
        committed = pipe.commit(proposed.evidence_id)

        before_insufficient = evidence_insufficient(
            0 if bkt is None else bkt.observation_count
        )

        bkt, _ = apply_observation_from_evidence(
            evidence=committed,
            graph=graph,
            state=bkt,
            knowledge_point_id=_PRIMARY_KP,
            updated_at=occurred,
            take_immutable_snapshot=False,
        )
        fsrs = apply_review_from_evidence(
            evidence=committed,
            graph=graph,
            state=fsrs,
            knowledge_point_id=_PRIMARY_KP,
            review_datetime=occurred,
        )
        assert bkt is not None and fsrs is not None

        snap = _snapshot_from_engines(
            bkt=bkt, fsrs=fsrs, step=i, taken_at=occurred
        )
        view = read_view_from_snapshot(snap)
        snaps.append(snap)
        views.append(view)
        insufficient_flags.append(view.evidence_insufficient)

        # (a) three version pins on every snapshot
        assert snap.algorithm_bkt == ALGORITHM_BKT == "bkt:v1"
        assert snap.algorithm_fsrs == ALGORITHM_FSRS == "fsrs:v6"
        assert snap.blend_formula_version == BLEND_FORMULA_VERSION == "mastery-blend:v1"

        # (b) R component comes from FSRS engine output, not a hand-tuned constant
        fsrs_fields = fsrs.to_mastery_fsrs_fields()
        assert view.retrievability == pytest.approx(float(fsrs_fields["retrievability"]))
        expected_dm = display_mastery(
            p_know=bkt.p_know,
            retrievability=float(fsrs_fields["retrievability"]),
            transfer_readiness=bkt.transfer_readiness,
        )
        assert view.display_mastery == pytest.approx(expected_dm, abs=1e-12)

        # (d) flip around the 3rd evidence (index 2): before True → after False
        if i == 2:
            assert before_insufficient is True
            assert view.evidence_insufficient is False
            assert bkt.observation_count == 3

    leaf_map = _sibling_views(graph=graph, primary_view=views[-1])
    rollup = rollup_l2(
        graph=graph,
        l2_id="ALG-QUAD",
        student_id=STUDENT_A_ID,
        leaf_views=leaf_map,
    )
    assert rollup.blend_formula_version == "mastery-blend:v1"
    assert _PRIMARY_KP in rollup.leaf_knowledge_point_ids

    return {
        "snapshots": [s.to_dict() for s in snaps],
        "views": [v.to_contract_dict() for v in views],
        "rollup": rollup.to_contract_dict(),
        "insufficient_flags": insufficient_flags,
        "final_fsrs_r": float(fsrs.to_mastery_fsrs_fields()["retrievability"]),  # type: ignore[union-attr]
        "final_display_mastery": views[-1].display_mastery,
    }


def test_full_chain_bkt_fsrs_blend_l2_replay_deterministic() -> None:
    """Gate close: joint BKT∥FSRS→Snapshot→blend→L2; replay twice field-identical."""
    first = _run_full_chain()
    second = _run_full_chain()

    assert first["snapshots"] == second["snapshots"]
    assert first["views"] == second["views"]
    assert first["rollup"] == second["rollup"]
    assert first["insufficient_flags"] == [True, True, False, False]
    assert second["insufficient_flags"] == first["insufficient_flags"]

    # display_mastery R-leg is live FSRS output (not the default 0.0 hand param)
    assert first["final_fsrs_r"] > 0.0
    assert first["final_display_mastery"] == pytest.approx(
        display_mastery(
            p_know=first["views"][-1]["p_know"],
            retrievability=first["final_fsrs_r"],
            transfer_readiness=first["views"][-1]["transfer_readiness"],
        ),
        abs=1e-12,
    )
