"""Resolved gate — MISTAKE_ENGINE §6 (deterministic; 铁律 7).

Same L4 must simultaneously satisfy:
  (a) 1× independent variant correct (VariantCorrect, hint_level=0)
  (b) 1× spaced reassessment correct (SpacedCorrect or FSRS Good/Easy on due review)
  (c) no open Recurring for the same root_family
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from fsrs import Rating

from ailos_domain.evidence.models import Evidence, EvidenceStatus
from ailos_domain.evidence.weights import EvidenceType
from ailos_domain.forgetting.service import rating_from_evidence_type
from ailos_domain.mistake.errors import MistakeResolutionRejected
from ailos_domain.mistake.models import Mistake, MistakeState
from ailos_domain.mistake.taxonomy import RootFamily

# FSRS ratings that count as successful spaced reassessment (§6 / §5).
_SPACED_SUCCESS_RATINGS: frozenset[int] = frozenset({int(Rating.Good), int(Rating.Easy)})


@dataclass(frozen=True, slots=True)
class ResolutionCheck:
    """Deterministic breakdown of §6 conditions."""

    has_independent_variant: bool
    has_spaced_reassessment: bool
    no_open_recurring: bool
    l4_id: str | None
    root_family: str | None

    @property
    def may_resolve(self) -> bool:
        return (
            self.has_independent_variant
            and self.has_spaced_reassessment
            and self.no_open_recurring
            and self.l4_id is not None
        )

    def reject_reason(self) -> str:
        missing: list[str] = []
        if not self.has_independent_variant:
            missing.append("(a) independent VariantCorrect hint_level=0")
        if not self.has_spaced_reassessment:
            missing.append("(b) spaced reassessment SpacedCorrect|FSRS Good/Easy on due")
        if not self.no_open_recurring:
            missing.append("(c) no open same-root_family Recurring")
        if self.l4_id is None:
            missing.append("L4 binding required")
        return "Resolved rejected — missing: " + "; ".join(missing)


def evaluate_resolution(
    mistake: Mistake,
    evidences: Sequence[Evidence],
    *,
    open_recurring_same_family: bool,
) -> ResolutionCheck:
    """Pure §6 check. Bookmark-only never qualifies."""
    l4 = mistake.primary_l4_id
    family = mistake.root_family.value if mistake.root_family else None
    committed = [
        e
        for e in evidences
        if e.status == EvidenceStatus.COMMITTED.value
        and e.student_id == mistake.student_id
        and l4 is not None
        and l4 in e.knowledge_point_ids
    ]
    has_a = any(_is_independent_variant(e, mistake.mistake_id) for e in committed)
    has_b = any(_is_spaced_reassessment_success(e, mistake.mistake_id) for e in committed)
    return ResolutionCheck(
        has_independent_variant=has_a,
        has_spaced_reassessment=has_b,
        no_open_recurring=not open_recurring_same_family,
        l4_id=l4,
        root_family=family,
    )


def assert_may_resolve(check: ResolutionCheck) -> None:
    if not check.may_resolve:
        raise MistakeResolutionRejected(check.reject_reason())


def has_open_recurring_same_family(
    registry_mistakes: Sequence[Mistake],
    *,
    student_id: UUID,
    l4_id: str,
    root_family: RootFamily | str,
    exclude_mistake_id: UUID | None = None,
) -> bool:
    """§6 (c): any peer Mistake still in Recurring with same (student, L4, family)."""
    family = (
        root_family.value if isinstance(root_family, RootFamily) else root_family
    )
    for m in registry_mistakes:
        if exclude_mistake_id is not None and m.mistake_id == exclude_mistake_id:
            continue
        if m.student_id != student_id:
            continue
        if m.primary_l4_id != l4_id:
            continue
        if m.root_family is None or m.root_family.value != family:
            continue
        if m.state is MistakeState.RECURRING or m.open_recurring:
            return True
    return False


def _is_independent_variant(evidence: Evidence, mistake_id: UUID) -> bool:
    if evidence.type != EvidenceType.VARIANT_CORRECT.value:
        return False
    validity = dict(evidence.validity)
    if validity.get("hint_level", 0) != 0:
        return False
    mid = validity.get("mistake_id")
    if mid is not None and mid != str(mistake_id):
        return False
    return True


def _is_spaced_reassessment_success(evidence: Evidence, mistake_id: UUID) -> bool:
    """Condition (b): spaced review that met due AND scored SpacedCorrect or Good/Easy.

    Early re-drill before FSRS due must NOT count — even if typed SpacedCorrect.
    """
    validity = dict(evidence.validity)
    mid = validity.get("mistake_id")
    if mid is not None and mid != str(mistake_id):
        return False
    if not validity.get("mastery_verification_review", False):
        return False
    if not _due_was_met(validity):
        return False

    if evidence.type == EvidenceType.SPACED_CORRECT.value:
        return True

    # Alternate path: FSRS rating Good/Easy on the verification review.
    rating = validity.get("fsrs_rating")
    if rating is not None:
        try:
            return int(rating) in _SPACED_SUCCESS_RATINGS
        except (TypeError, ValueError):
            return False
    try:
        mapped = rating_from_evidence_type(evidence.type)
    except Exception:
        return False
    return int(mapped) in _SPACED_SUCCESS_RATINGS


def _due_was_met(validity: dict) -> bool:
    """§8: re-drill before due must not impersonate SpacedCorrect for Resolved."""
    if validity.get("due_met") is False:
        return False
    due_raw = validity.get("fsrs_due_at")
    reviewed_raw = validity.get("reviewed_at")
    if due_raw is None or reviewed_raw is None:
        # Explicit due_met=True allowed when caller already computed.
        return bool(validity.get("due_met", False))
    due = _parse_dt(due_raw)
    reviewed = _parse_dt(reviewed_raw)
    if due is None or reviewed is None:
        return False
    return reviewed >= due


def _parse_dt(raw: object) -> datetime | None:
    if isinstance(raw, datetime):
        return raw
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None
