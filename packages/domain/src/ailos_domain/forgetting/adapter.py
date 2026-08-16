"""Official py-fsrs adapter — deterministic Scheduler (fuzzing off).

Authority: DETERMINISTIC_AI_BOUNDARY §1.1 (ts-fsrs / py-fsrs); DATA_EVIDENCE §6.
Forbidden: hand-rolled Ebbinghaus as production scheduler.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fsrs import Card, Rating, Scheduler

from ailos_domain.forgetting.models import ALGORITHM_FSRS, FsrsMemoryState

# Pin desired retention to OD-TARGET-R proposal default.
DESIRED_RETENTION = 0.9


def build_scheduler(*, desired_retention: float = DESIRED_RETENTION) -> Scheduler:
    """Production scheduler: official defaults, fuzzing disabled for determinism."""
    return Scheduler(desired_retention=desired_retention, enable_fuzzing=False)


def new_card(*, card_id: int | None = None, due: datetime | None = None) -> Card:
    if card_id is None and due is None:
        return Card()
    kwargs: dict[str, Any] = {}
    if card_id is not None:
        kwargs["card_id"] = card_id
    if due is not None:
        kwargs["due"] = due
    return Card(**kwargs)


def card_from_payload(payload: dict[str, Any] | Any) -> Card:
    if isinstance(payload, Card):
        return payload
    return Card.from_dict(dict(payload))


def card_to_payload(card: Card) -> dict[str, Any]:
    return card.to_dict()


def review_card(
    scheduler: Scheduler,
    card: Card,
    rating: Rating | int,
    *,
    review_datetime: datetime | None = None,
) -> tuple[Card, Rating]:
    """Single deterministic review step via official library."""
    rating_enum = rating if isinstance(rating, Rating) else Rating(int(rating))
    updated, _log = scheduler.review_card(
        card=card, rating=rating_enum, review_datetime=review_datetime
    )
    return updated, rating_enum


def retrievability_at(
    scheduler: Scheduler, card: Card, *, current_datetime: datetime | None = None
) -> float:
    return float(
        scheduler.get_card_retrievability(card, current_datetime=current_datetime)
    )


def memory_fields_from_card(
    scheduler: Scheduler,
    card: Card,
    *,
    last_rating: int | None,
    current_datetime: datetime | None = None,
) -> dict[str, Any]:
    """Map official Card → SCHEMA FSRS fields."""
    r = retrievability_at(scheduler, card, current_datetime=current_datetime)
    return {
        "stability_days": card.stability,
        "difficulty": card.difficulty,
        "retrievability": r,
        "fsrs_due_at": card.due,
        "last_rating": last_rating,
        "last_review_at": card.last_review,
        "algorithm_fsrs": ALGORITHM_FSRS,
        "card_payload": card_to_payload(card),
    }


def apply_fields_to_state(state: FsrsMemoryState, fields: dict[str, Any]) -> FsrsMemoryState:
    return FsrsMemoryState(
        key=state.key,
        stability_days=fields["stability_days"],
        difficulty=fields["difficulty"],
        retrievability=float(fields["retrievability"]),
        fsrs_due_at=fields["fsrs_due_at"],
        last_rating=fields["last_rating"],
        last_review_at=fields["last_review_at"],
        algorithm_fsrs=str(fields["algorithm_fsrs"]),
        card_payload=fields["card_payload"],
    )


# Re-export Rating for domain callers (values 1–4 match SCHEMA last_rating).
__all__ = [
    "DESIRED_RETENTION",
    "Rating",
    "Scheduler",
    "apply_fields_to_state",
    "build_scheduler",
    "card_from_payload",
    "card_to_payload",
    "memory_fields_from_card",
    "new_card",
    "retrievability_at",
    "review_card",
]
