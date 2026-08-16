"""Mastery write gate — no update without committed Evidence (T-P4 / R-EVD-01).

TP-07 only provides the gate. BKT/FSRS writers land in later TPs and must call
``assert_may_update_mastery`` before mutating mastery_state / mastery_competency.
"""

from __future__ import annotations

from ailos_domain.evidence.models import Evidence, EvidenceStatus


class MasteryUpdateForbiddenError(RuntimeError):
    """Raised when Mastery/mastery_competency write is attempted without commit."""


def assert_may_update_mastery(evidence: Evidence) -> None:
    """AC: 无 commit 不碰 Mastery — including mastery_competency Bloom vectors."""
    if evidence.status != EvidenceStatus.COMMITTED.value:
        raise MasteryUpdateForbiddenError(
            f"mastery write forbidden until Evidence committed; "
            f"evidence_id={evidence.evidence_id} status={evidence.status!r}"
        )


def assert_may_update_mastery_competency(evidence: Evidence) -> None:
    """Alias gate for Bloom vector writes — same rule as Mastery (完成≠掌握)."""
    assert_may_update_mastery(evidence)
