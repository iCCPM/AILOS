"""AI interaction / proposal models — proposed-only until commit (T-P5)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.ai.audit import AuditFields
from ailos_domain.ai.registry import AICapability, AIRole


class ProposalStatus(StrEnum):
    PROPOSED = "proposed"
    REJECTED = "rejected"
    COMMITTED = "committed"
    DISPUTED = "disputed"


# Content Engine pipeline placeholder kinds (TP-21 will own the full pipeline).
class ContentDraftStatus(StrEnum):
    DRAFT = "draft"
    PENDING_PIPELINE = "pending_content_pipeline"


@dataclass(frozen=True, slots=True)
class ContentDraftPlaceholder:
    """Generating capability output parked for Content Engine (TP-21)."""

    draft_id: UUID
    draft_type: str
    content_body: str
    knowledge_point_ids: tuple[str, ...]
    status: str = ContentDraftStatus.PENDING_PIPELINE.value

    def to_dict(self) -> dict[str, Any]:
        return {
            "draft_id": str(self.draft_id),
            "draft_type": self.draft_type,
            "content_body": self.content_body,
            "knowledge_point_ids": list(self.knowledge_point_ids),
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class AIProposal:
    """AI product in proposed form only — never Evidence until domain commit."""

    proposal_id: UUID
    interaction_id: UUID
    student_id: UUID
    role: str
    capability: str | None
    status: str
    payload: Mapping[str, Any]
    audit: AuditFields
    reviewed: bool = False
    counts_as_evidence: bool = False
    content_draft: ContentDraftPlaceholder | None = None
    dispute_reason: str | None = None
    domain_command_type: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", dict(self.payload))
        if self.counts_as_evidence and self.status != ProposalStatus.COMMITTED.value:
            raise ValueError("counts_as_evidence only allowed after commit")

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": str(self.proposal_id),
            "interaction_id": str(self.interaction_id),
            "student_id": str(self.student_id),
            "role": self.role,
            "capability": self.capability,
            "status": self.status,
            "payload": dict(self.payload),
            "audit": self.audit.to_dict(),
            "reviewed": self.reviewed,
            "counts_as_evidence": self.counts_as_evidence,
            "content_draft": (
                self.content_draft.to_dict() if self.content_draft else None
            ),
            "dispute_reason": self.dispute_reason,
            "domain_command_type": self.domain_command_type,
            "created_at": self.created_at.isoformat(),
        }

    def with_status(
        self,
        status: ProposalStatus,
        *,
        reviewed: bool | None = None,
        counts_as_evidence: bool = False,
        dispute_reason: str | None = None,
        domain_command_type: str | None = None,
    ) -> AIProposal:
        return replace(
            self,
            status=status.value,
            reviewed=self.reviewed if reviewed is None else reviewed,
            counts_as_evidence=counts_as_evidence,
            dispute_reason=(
                dispute_reason if dispute_reason is not None else self.dispute_reason
            ),
            domain_command_type=(
                domain_command_type
                if domain_command_type is not None
                else self.domain_command_type
            ),
        )


@dataclass(frozen=True, slots=True)
class AIInteraction:
    """One audited AI turn (DOMAIN §2.16)."""

    interaction_id: UUID
    student_id: UUID
    role: AIRole
    capability: AICapability | None
    model_id: str
    prompt: Mapping[str, Any]
    raw_output: Mapping[str, Any] | str
    audit: AuditFields
    proposal_id: UUID | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_dict(self) -> dict[str, Any]:
        return {
            "interaction_id": str(self.interaction_id),
            "student_id": str(self.student_id),
            "role": self.role.value,
            "capability": self.capability.value if self.capability else None,
            "model_id": self.model_id,
            "prompt": dict(self.prompt),
            "raw_output": (
                dict(self.raw_output)
                if isinstance(self.raw_output, Mapping)
                else self.raw_output
            ),
            "audit": self.audit.to_dict(),
            "proposal_id": str(self.proposal_id) if self.proposal_id else None,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class ProposalRegistry:
    _by_id: dict[UUID, AIProposal] = field(default_factory=dict)

    def put(self, proposal: AIProposal) -> None:
        self._by_id[proposal.proposal_id] = proposal

    def get(self, proposal_id: UUID) -> AIProposal | None:
        return self._by_id.get(proposal_id)

    def require(self, proposal_id: UUID) -> AIProposal:
        row = self.get(proposal_id)
        if row is None:
            from ailos_domain.ai.errors import ProposalLifecycleError

            raise ProposalLifecycleError(f"unknown proposal_id {proposal_id}")
        return row

    def all(self) -> tuple[AIProposal, ...]:
        return tuple(self._by_id.values())


def new_interaction_id() -> UUID:
    return uuid4()


def new_proposal_id() -> UUID:
    return uuid4()


def new_command_id() -> UUID:
    return uuid4()
