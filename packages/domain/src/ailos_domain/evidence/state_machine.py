"""Evidence status transitions — authority: AILOS_STATE_MACHINES.md §5."""

from __future__ import annotations

from ailos_domain.evidence.models import EvidenceStatus

# (from_status, to_status)
_ALLOWED: frozenset[tuple[str, str]] = frozenset(
    {
        (EvidenceStatus.PROPOSED.value, EvidenceStatus.COMMITTED.value),
        (EvidenceStatus.PROPOSED.value, EvidenceStatus.REJECTED.value),
        (EvidenceStatus.COMMITTED.value, EvidenceStatus.DISPUTED.value),
        (EvidenceStatus.DISPUTED.value, EvidenceStatus.SUPERSEDED.value),
        (EvidenceStatus.COMMITTED.value, EvidenceStatus.SUPERSEDED.value),
    }
)


class IllegalEvidenceTransition(ValueError):
    """Transition not listed in STATE_MACHINES §5."""


def assert_transition(from_status: str, to_status: str) -> None:
    if (from_status, to_status) not in _ALLOWED:
        raise IllegalEvidenceTransition(
            f"illegal evidence transition {from_status!r} → {to_status!r}"
        )


def allowed_targets(from_status: str) -> frozenset[str]:
    return frozenset(to for frm, to in _ALLOWED if frm == from_status)
