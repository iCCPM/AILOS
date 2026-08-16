"""AI Orchestrator — Hybrid propose path; LLM never writes kernel (T-P5 / 铁律 2).

Flow:
  Client → Application → AIOrchestrator.interact
    → Policy → ModelRouter (stub) → OutputValidator
    → AIInteractionCreated (+ AIProposalRejected | proposed AIProposal)
  Application commit_proposal → AIProposalCommitted (+ DomainCommandEnvelope)
  Uncommitted proposals are never Evidence and never touch Mastery.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Callable
from uuid import UUID, uuid4

from ailos_domain.ai.audit import VALIDATOR_VERSION, build_audit
from ailos_domain.ai.errors import (
    AIOrchestratorError,
    CapabilityBoundaryError,
    OutputValidationError,
    ProposalLifecycleError,
    RoleCapabilityRequiredError,
)
from ailos_domain.ai.models import (
    AIInteraction,
    AIProposal,
    ContentDraftPlaceholder,
    ContentDraftStatus,
    ProposalRegistry,
    ProposalStatus,
    new_command_id,
    new_interaction_id,
    new_proposal_id,
)
from ailos_domain.ai.ports import ModelRouter, OcrTool, PolicyEngine, StubPolicy
from ailos_domain.ai.registry import (
    AICapability,
    AIRole,
    assert_role_capability,
    parse_capability,
    parse_role,
)
from ailos_domain.ai.validator import OutputValidator
from ailos_domain.events.envelope import EventEnvelope
from ailos_domain.events.store import InMemoryEventStore
from ailos_domain.knowledge.graph import KnowledgeGraph

# EVENT_MODEL §1 AI — do not invent names.
EVENT_AI_INTERACTION_CREATED = "AIInteractionCreated"
EVENT_AI_PROPOSAL_REJECTED = "AIProposalRejected"
EVENT_AI_PROPOSAL_COMMITTED = "AIProposalCommitted"

AI_EVENT_TYPES: frozenset[str] = frozenset(
    {
        EVENT_AI_INTERACTION_CREATED,
        EVENT_AI_PROPOSAL_REJECTED,
        EVENT_AI_PROPOSAL_COMMITTED,
    }
)

# Reviewing: unreviewed products must not become Evidence (AI_ARCHITECTURE §2.9).
DomainCommitHook = Callable[[AIProposal], Mapping[str, Any]]


@dataclass(frozen=True, slots=True)
class DomainCommandEnvelope:
    """Application-facing command produced only after validated commit.

    AI never invokes domain write services; the application layer dispatches this.
    """

    command_id: UUID
    command_type: str
    student_id: UUID
    payload: Mapping[str, Any]
    proposal_id: UUID
    audit: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "command_id": str(self.command_id),
            "command_type": self.command_type,
            "student_id": str(self.student_id),
            "payload": dict(self.payload),
            "proposal_id": str(self.proposal_id),
            "audit": dict(self.audit),
        }


@dataclass(frozen=True, slots=True)
class InteractResult:
    interaction: AIInteraction
    proposal: AIProposal | None
    rejected: bool
    dispute: bool
    rejection_reason: str | None = None
    events: tuple[EventEnvelope, ...] = ()

    @property
    def is_proposed(self) -> bool:
        return self.proposal is not None and self.proposal.status == ProposalStatus.PROPOSED.value


@dataclass
class AIOrchestrator:
    """Runtime structure from AI_ARCHITECTURE §3 — stub tools only in TP-18."""

    store: InMemoryEventStore
    graph: KnowledgeGraph
    model_router: ModelRouter
    policy: PolicyEngine = field(default_factory=StubPolicy)
    ocr: OcrTool | None = None
    proposals: ProposalRegistry = field(default_factory=ProposalRegistry)
    producer_context: str = "ai_orchestrator"
    twin_version_in: str = "twin:v0"

    def __post_init__(self) -> None:
        self._validator = OutputValidator(graph=self.graph)

    def interact(
        self,
        *,
        student_id: UUID,
        role: str | None,
        prompt: Mapping[str, Any],
        capability: str | None = None,
        actor: str = "ai",
        twin_version_in: str | None = None,
        state_diff_snapshot_id: str | None = None,
        command_id: UUID | None = None,
        occurred_at: datetime | None = None,
        use_ocr_image_ref: str | None = None,
    ) -> InteractResult:
        """Run one AI turn. Undeclared role → refuse. Bad output → Rejected, no kernel write."""
        parsed_role = parse_role(role)
        parsed_cap = parse_capability(capability)
        assert_role_capability(role=parsed_role, capability=parsed_cap)

        if parsed_cap is AICapability.OCR_ANALYSIS and use_ocr_image_ref is not None:
            if self.ocr is None:
                raise AIOrchestratorError("OCR Analysis requires an OcrTool")
            raw_output: Mapping[str, Any] | str = dict(self.ocr.analyze(use_ocr_image_ref))
        else:
            self.policy.check(
                role=parsed_role.value,
                capability=parsed_cap.value if parsed_cap else None,
                prompt=dict(prompt),
            )
            raw_output = self.model_router.complete(
                role=parsed_role.value,
                capability=parsed_cap.value if parsed_cap else None,
                prompt=dict(prompt),
            )

        interaction_id = new_interaction_id()
        proposal_id = new_proposal_id()
        cmd_id = command_id or new_command_id()
        twin_ver = twin_version_in or self.twin_version_in
        when = occurred_at or datetime.now(UTC)

        audit = build_audit(
            command_id=cmd_id,
            actor=actor,
            model_id=self.model_router.model_id,
            prompt=prompt,
            output=raw_output if isinstance(raw_output, Mapping) else {"raw": raw_output},
            twin_version_in=twin_ver,
            state_diff_snapshot_id=state_diff_snapshot_id,
        )

        interaction = AIInteraction(
            interaction_id=interaction_id,
            student_id=student_id,
            role=parsed_role,
            capability=parsed_cap,
            model_id=self.model_router.model_id,
            prompt=dict(prompt),
            raw_output=raw_output,
            audit=audit,
            proposal_id=proposal_id,
            created_at=when,
        )

        events: list[EventEnvelope] = []
        created = EventEnvelope.create(
            event_type=EVENT_AI_INTERACTION_CREATED,
            student_id=student_id,
            producer_context=self.producer_context,
            payload={
                **interaction.to_dict(),
                "ai_raw": (
                    raw_output if isinstance(raw_output, str) else dict(raw_output)
                ),
            },
            event_id=uuid4(),
            occurred_at=when,
            causation_id=cmd_id,
            correlation_id=interaction_id,
        )
        self.store.append(created)
        events.append(created)

        validation = self._validator.validate(raw_output, capability=parsed_cap)
        if not validation.ok:
            rejected = self._reject(
                student_id=student_id,
                interaction=interaction,
                proposal_id=proposal_id,
                reason=validation.reason or "validation failed",
                payload=validation.parsed or {"raw": raw_output},
                when=when,
            )
            events.append(rejected)
            return InteractResult(
                interaction=interaction,
                proposal=self.proposals.get(proposal_id),
                rejected=True,
                dispute=False,
                rejection_reason=validation.reason,
                events=tuple(events),
            )

        assert validation.parsed is not None
        try:
            proposal = self._build_proposal(
                interaction=interaction,
                proposal_id=proposal_id,
                parsed=validation.parsed,
                dispute=validation.dispute,
                when=when,
            )
        except (CapabilityBoundaryError, OutputValidationError) as exc:
            rejected = self._reject(
                student_id=student_id,
                interaction=interaction,
                proposal_id=proposal_id,
                reason=str(exc),
                payload=validation.parsed,
                when=when,
            )
            events.append(rejected)
            return InteractResult(
                interaction=interaction,
                proposal=self.proposals.get(proposal_id),
                rejected=True,
                dispute=False,
                rejection_reason=str(exc),
                events=tuple(events),
            )

        self.proposals.put(proposal)

        if proposal.status == ProposalStatus.DISPUTED.value:
            # OCR low confidence → Dispute; still no kernel write / no Evidence.
            disputed_evt = EventEnvelope.create(
                event_type=EVENT_AI_PROPOSAL_REJECTED,
                student_id=student_id,
                producer_context=self.producer_context,
                payload={
                    "proposal": proposal.to_dict(),
                    "reason": proposal.dispute_reason,
                    "dispute": True,
                    "kernel_changed": False,
                    **audit.to_dict(),
                },
                event_id=uuid4(),
                occurred_at=when,
                causation_id=interaction_id,
                correlation_id=interaction_id,
            )
            self.store.append(disputed_evt)
            events.append(disputed_evt)
            return InteractResult(
                interaction=interaction,
                proposal=proposal,
                rejected=True,
                dispute=True,
                rejection_reason=proposal.dispute_reason,
                events=tuple(events),
            )

        return InteractResult(
            interaction=interaction,
            proposal=proposal,
            rejected=False,
            dispute=False,
            events=tuple(events),
        )

    def commit_proposal(
        self,
        proposal_id: UUID,
        *,
        domain_command_type: str,
        domain_payload: Mapping[str, Any] | None = None,
        actor: str = "system",
        reviewed: bool = False,
        occurred_at: datetime | None = None,
        commit_hook: DomainCommitHook | None = None,
    ) -> tuple[AIProposal, DomainCommandEnvelope, EventEnvelope]:
        """Sole path from AI proposal → domain command envelope + AIProposalCommitted.

        Does not call mastery / evidence / goal writers. Application must dispatch
        the returned DomainCommandEnvelope. Reviewing products require reviewed=True.
        """
        proposal = self.proposals.require(proposal_id)
        if proposal.status not in {
            ProposalStatus.PROPOSED.value,
            ProposalStatus.DISPUTED.value,
        }:
            raise ProposalLifecycleError(
                f"cannot commit proposal in status {proposal.status!r}"
            )
        if proposal.capability == AICapability.REVIEWING.value and not reviewed:
            raise ProposalLifecycleError(
                "Reviewing products require reviewed=True before commit; "
                "unreviewed products are not Evidence"
            )
        if proposal.status == ProposalStatus.DISPUTED.value:
            raise ProposalLifecycleError(
                "Disputed OCR/proposal cannot commit until re-validated"
            )

        when = occurred_at or datetime.now(UTC)
        committed = proposal.with_status(
            ProposalStatus.COMMITTED,
            reviewed=True if proposal.capability == AICapability.REVIEWING.value else reviewed,
            counts_as_evidence=False,  # Evidence only via TP-07 after domain command
            domain_command_type=domain_command_type,
        )
        self.proposals.put(committed)

        cmd = DomainCommandEnvelope(
            command_id=uuid4(),
            command_type=domain_command_type,
            student_id=committed.student_id,
            payload=dict(domain_payload or committed.payload),
            proposal_id=committed.proposal_id,
            audit=committed.audit.to_dict(),
        )

        hook_result: Mapping[str, Any] = {}
        if commit_hook is not None:
            hook_result = dict(commit_hook(committed))

        event = EventEnvelope.create(
            event_type=EVENT_AI_PROPOSAL_COMMITTED,
            student_id=committed.student_id,
            producer_context=self.producer_context,
            payload={
                "proposal": committed.to_dict(),
                "domain_command": cmd.to_dict(),
                "committed": {
                    "command_type": domain_command_type,
                    "proposal_id": str(committed.proposal_id),
                    **hook_result,
                },
                "actor": actor,
                **committed.audit.to_dict(),
            },
            event_id=uuid4(),
            occurred_at=when,
            causation_id=committed.interaction_id,
            correlation_id=committed.interaction_id,
        )
        self.store.append(event)
        return committed, cmd, event

    def reject_proposal(
        self,
        proposal_id: UUID,
        *,
        reason: str,
        occurred_at: datetime | None = None,
    ) -> tuple[AIProposal, EventEnvelope]:
        proposal = self.proposals.require(proposal_id)
        if proposal.status != ProposalStatus.PROPOSED.value:
            raise ProposalLifecycleError(
                f"cannot reject proposal in status {proposal.status!r}"
            )
        when = occurred_at or datetime.now(UTC)
        rejected = proposal.with_status(
            ProposalStatus.REJECTED,
            dispute_reason=reason,
        )
        self.proposals.put(rejected)
        event = EventEnvelope.create(
            event_type=EVENT_AI_PROPOSAL_REJECTED,
            student_id=rejected.student_id,
            producer_context=self.producer_context,
            payload={
                "proposal": rejected.to_dict(),
                "reason": reason,
                "kernel_changed": False,
                **rejected.audit.to_dict(),
            },
            event_id=uuid4(),
            occurred_at=when,
            causation_id=rejected.interaction_id,
            correlation_id=rejected.interaction_id,
        )
        self.store.append(event)
        return rejected, event

    def _build_proposal(
        self,
        *,
        interaction: AIInteraction,
        proposal_id: UUID,
        parsed: Mapping[str, Any],
        dispute: bool,
        when: datetime,
    ) -> AIProposal:
        cap = interaction.capability
        content_draft = None
        status = ProposalStatus.PROPOSED
        dispute_reason = None

        if cap is AICapability.DIAGNOSING:
            # Extra guard already in validator; belt-and-suspenders.
            for key in ("formal_gaps", "drum", "is_drum", "gap_ids"):
                if key in parsed and parsed[key] not in (None, [], {}, False):
                    raise CapabilityBoundaryError(
                        f"Diagnosing invented formal gap via {key!r}"
                    )

        if cap is AICapability.GENERATING:
            kps = tuple(parsed.get("knowledge_point_ids") or ())
            content_draft = ContentDraftPlaceholder(
                draft_id=uuid4(),
                draft_type=str(parsed["draft_type"]),
                content_body=str(parsed["content_body"]),
                knowledge_point_ids=tuple(str(k) for k in kps),
                status=ContentDraftStatus.PENDING_PIPELINE.value,
            )

        if cap is AICapability.OCR_ANALYSIS and dispute:
            status = ProposalStatus.DISPUTED
            dispute_reason = "ocr_confidence_below_threshold"

        if cap is AICapability.REVIEWING:
            # Unreviewed: stays proposed; counts_as_evidence stays False.
            pass

        return AIProposal(
            proposal_id=proposal_id,
            interaction_id=interaction.interaction_id,
            student_id=interaction.student_id,
            role=interaction.role.value,
            capability=cap.value if cap else None,
            status=status.value,
            payload=dict(parsed),
            audit=interaction.audit,
            reviewed=False,
            counts_as_evidence=False,
            content_draft=content_draft,
            dispute_reason=dispute_reason,
            created_at=when,
        )

    def _reject(
        self,
        *,
        student_id: UUID,
        interaction: AIInteraction,
        proposal_id: UUID,
        reason: str,
        payload: Mapping[str, Any],
        when: datetime,
    ) -> EventEnvelope:
        rejected = AIProposal(
            proposal_id=proposal_id,
            interaction_id=interaction.interaction_id,
            student_id=student_id,
            role=interaction.role.value,
            capability=(
                interaction.capability.value if interaction.capability else None
            ),
            status=ProposalStatus.REJECTED.value,
            payload=dict(payload),
            audit=interaction.audit,
            dispute_reason=reason,
            created_at=when,
        )
        self.proposals.put(rejected)
        event = EventEnvelope.create(
            event_type=EVENT_AI_PROPOSAL_REJECTED,
            student_id=student_id,
            producer_context=self.producer_context,
            payload={
                "proposal": rejected.to_dict(),
                "reason": reason,
                "kernel_changed": False,
                **interaction.audit.to_dict(),
            },
            event_id=uuid4(),
            occurred_at=when,
            causation_id=interaction.interaction_id,
            correlation_id=interaction.interaction_id,
        )
        self.store.append(event)
        return event


def require_role_declared(role: str | None) -> AIRole:
    """Public helper — undeclared role refuses before any model call."""
    if role is None or not str(role).strip():
        raise RoleCapabilityRequiredError("role is required on every AI interaction")
    return parse_role(role)
