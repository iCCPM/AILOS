"""Recall-first — T-P7 / Learning Science: due FSRS suppresses new lessons.

Reads forgetting due side (TP-08 fsrs_due_at); does not reimplement FSRS scheduling.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from ailos_domain.forgetting.models import FsrsMemoryState
from ailos_domain.time.schedule import ScheduleItemKind


@dataclass(frozen=True, slots=True)
class DueRecallCard:
    """Planning-side due card — assembled from TP-08 read fields."""

    knowledge_point_id: str
    fsrs_due_at: datetime
    retrievability: float
    estimated_minutes: int = 15

    def to_dict(self) -> dict[str, object]:
        return {
            "knowledge_point_id": self.knowledge_point_id,
            "fsrs_due_at": self.fsrs_due_at.isoformat(),
            "retrievability": self.retrievability,
            "estimated_minutes": self.estimated_minutes,
        }


def list_due_cards(
    states: Sequence[FsrsMemoryState],
    *,
    now: datetime,
    default_minutes: int = 15,
) -> tuple[DueRecallCard, ...]:
    """Due queue: fsrs_due_at <= now. Sort by due ascending, then KP id."""
    due: list[DueRecallCard] = []
    for state in states:
        if state.fsrs_due_at is None:
            continue
        if state.fsrs_due_at <= now:
            due.append(
                DueRecallCard(
                    knowledge_point_id=state.key.knowledge_point_id,
                    fsrs_due_at=state.fsrs_due_at,
                    retrievability=state.retrievability,
                    estimated_minutes=default_minutes,
                )
            )
    due.sort(key=lambda c: (c.fsrs_due_at, c.knowledge_point_id))
    return tuple(due)


def list_due_from_mastery_fields(
    rows: Sequence[Mapping[str, object]],
    *,
    now: datetime,
    default_minutes: int = 15,
) -> tuple[DueRecallCard, ...]:
    """Accept Snapshot / read-model dicts with fsrs_due_at + knowledge_point_id."""
    due: list[DueRecallCard] = []
    for row in rows:
        raw_due = row.get("fsrs_due_at")
        kid = row.get("knowledge_point_id")
        if not kid or raw_due is None:
            continue
        if isinstance(raw_due, datetime):
            due_at = raw_due
        else:
            due_at = datetime.fromisoformat(str(raw_due).replace("Z", "+00:00"))
        if due_at.tzinfo is None:
            raise ValueError("fsrs_due_at must be timezone-aware")
        if due_at <= now:
            due.append(
                DueRecallCard(
                    knowledge_point_id=str(kid),
                    fsrs_due_at=due_at,
                    retrievability=float(row.get("retrievability", 0.0)),
                    estimated_minutes=int(row.get("estimated_minutes", default_minutes)),
                )
            )
    due.sort(key=lambda c: (c.fsrs_due_at, c.knowledge_point_id))
    return tuple(due)


def recall_suppresses_new_lessons(due: Sequence[DueRecallCard]) -> bool:
    """T-P7: non-empty due queue suppresses ChainLearn (new lesson) entry."""
    return len(due) > 0


def filter_items_recall_first(
    *,
    chain_learn_allowed: bool,
    item_kind: ScheduleItemKind,
) -> bool:
    """Return False when a ChainLearn must be withheld due to recall priority."""
    if item_kind == ScheduleItemKind.CHAIN_LEARN and not chain_learn_allowed:
        return False
    return True
