"""FSRS service — L4 attachment + committed-Evidence gate (T-F1 / T-P4 / R-L4-01)."""

from __future__ import annotations

from datetime import datetime
from typing import Mapping
from uuid import UUID

from ailos_domain.evidence.mastery_gate import assert_may_update_mastery
from ailos_domain.evidence.models import Evidence
from ailos_domain.forgetting.adapter import (
    Rating,
    apply_fields_to_state,
    build_scheduler,
    card_from_payload,
    memory_fields_from_card,
    new_card,
    review_card,
)
from ailos_domain.forgetting.models import (
    ALGORITHM_FSRS,
    DEFAULT_FSRS_COMPETENCY,
    FsrsCardKey,
    FsrsMemoryState,
)
from ailos_domain.knowledge.grain import mastery_attachment_grain
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.skill import CANONICAL_BLOOM_LEVELS


class FsrsServiceError(ValueError):
    """Invalid FSRS attachment, rating, or evidence binding."""


# Deterministic Evidence.type → FSRS Rating (Assessment rules refine later; not LLM).
_EVIDENCE_TYPE_TO_RATING: Mapping[str, Rating] = {
    "Failure": Rating.Again,
    "CarelessError": Rating.Hard,
    "ScaffoldedCorrect": Rating.Hard,
    "IndependentCorrect": Rating.Good,
    "SpacedCorrect": Rating.Good,
    "TransferCorrect": Rating.Good,
    "VariantCorrect": Rating.Good,
    "ExplanationAdequate": Rating.Good,
    "ApplicationSuccess": Rating.Easy,
}


def resolve_attachment_grain(graph: KnowledgeGraph, knowledge_point_id: str) -> str:
    """Explicit grain for FSRS card. Never silently downgrade/upgrade.

    - L4 node → ``l4``
    - L2 without L4 descendants → ``l2_fallback``
    - L2 that already has L4 children → refuse (must attach to an L4 id)
    """
    node = graph.require_node(knowledge_point_id)
    if node.level == 4:
        return "l4"
    if node.level == 2:
        grain = mastery_attachment_grain(graph, knowledge_point_id)
        if grain == "l4":
            raise FsrsServiceError(
                f"FSRS must attach to an L4 under {knowledge_point_id!r}; "
                "silent L2 attach forbidden when L4 exists"
            )
        return "l2_fallback"
    raise FsrsServiceError(
        f"FSRS attachment only for L2/L4; got level={node.level} id={knowledge_point_id}"
    )


def rating_from_evidence_type(evidence_type: str) -> Rating:
    if evidence_type == "TimeOnTask":
        raise FsrsServiceError("TimeOnTask weight is 0; must not drive FSRS")
    try:
        return _EVIDENCE_TYPE_TO_RATING[evidence_type]
    except KeyError as exc:
        raise FsrsServiceError(
            f"no deterministic FSRS rating mapping for evidence type {evidence_type!r}"
        ) from exc


def initial_state(
    *,
    student_id: UUID,
    knowledge_point_id: str,
    graph: KnowledgeGraph,
    competency: str = DEFAULT_FSRS_COMPETENCY,
) -> FsrsMemoryState:
    if competency not in CANONICAL_BLOOM_LEVELS:
        raise FsrsServiceError(f"unknown competency {competency!r}")
    grain = resolve_attachment_grain(graph, knowledge_point_id)
    key = FsrsCardKey(
        student_id=student_id,
        knowledge_point_id=knowledge_point_id,
        competency=competency,
        grain=grain,
    )
    card = new_card()
    scheduler = build_scheduler()
    fields = memory_fields_from_card(scheduler, card, last_rating=None)
    return FsrsMemoryState(
        key=key,
        stability_days=fields["stability_days"],
        difficulty=fields["difficulty"],
        retrievability=float(fields["retrievability"]),
        fsrs_due_at=fields["fsrs_due_at"],
        last_rating=None,
        last_review_at=fields["last_review_at"],
        algorithm_fsrs=ALGORITHM_FSRS,
        card_payload=fields["card_payload"],
    )


def apply_review_from_evidence(
    *,
    evidence: Evidence,
    graph: KnowledgeGraph,
    state: FsrsMemoryState | None = None,
    knowledge_point_id: str | None = None,
    rating: Rating | int | None = None,
    review_datetime: datetime | None = None,
) -> FsrsMemoryState:
    """Advance FSRS only from committed Evidence (TP-07 gate). No LLM input."""
    assert_may_update_mastery(evidence)

    kp_id = knowledge_point_id or _pick_kp(evidence, state)
    if kp_id not in evidence.knowledge_point_ids:
        raise FsrsServiceError(
            f"knowledge_point_id {kp_id!r} not bound on evidence {evidence.evidence_id}"
        )

    competency = evidence.competency
    if state is None:
        # FSRS cards are Recall-axis by default (OD-FSRS-GRAIN); Evidence must match.
        if competency != DEFAULT_FSRS_COMPETENCY:
            raise FsrsServiceError(
                f"FSRS card competency defaults to {DEFAULT_FSRS_COMPETENCY!r}; "
                f"got evidence.competency={competency!r}"
            )
        state = initial_state(
            student_id=evidence.student_id,
            knowledge_point_id=kp_id,
            graph=graph,
            competency=competency,
        )
    else:
        if state.key.student_id != evidence.student_id:
            raise FsrsServiceError("evidence.student_id mismatch with FSRS card")
        if state.key.knowledge_point_id != kp_id:
            raise FsrsServiceError("knowledge_point_id mismatch with FSRS card")
        if state.key.competency != competency:
            raise FsrsServiceError(
                f"FSRS card competency={state.key.competency!r} "
                f"!= evidence.competency={competency!r}"
            )
        # Grain must stay explicit and unchanged for this attachment.
        expected = resolve_attachment_grain(graph, kp_id)
        if state.key.grain != expected:
            raise FsrsServiceError(
                f"grain mismatch: state={state.key.grain!r} expected={expected!r} "
                "(silent grain change forbidden)"
            )

    if evidence.weight == 0.0 or evidence.type == "TimeOnTask":
        raise FsrsServiceError("zero-weight evidence must not update FSRS")

    resolved_rating = (
        Rating(int(rating)) if rating is not None else rating_from_evidence_type(evidence.type)
    )
    scheduler = build_scheduler()
    card = card_from_payload(dict(state.card_payload))
    updated, used_rating = review_card(
        scheduler, card, resolved_rating, review_datetime=review_datetime
    )
    fields = memory_fields_from_card(
        scheduler,
        updated,
        last_rating=int(used_rating),
        current_datetime=review_datetime,
    )
    return apply_fields_to_state(state, fields)


def _pick_kp(evidence: Evidence, state: FsrsMemoryState | None) -> str:
    if state is not None:
        return state.key.knowledge_point_id
    if len(evidence.knowledge_point_ids) != 1:
        raise FsrsServiceError(
            "knowledge_point_id required when evidence binds multiple KPs"
        )
    return evidence.knowledge_point_ids[0]
