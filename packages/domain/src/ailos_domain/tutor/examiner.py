"""Examiner service — bank-first selection + AI Generating draft park (TP-19).

AI drafts go through AIProposalCommitted only as ParkContentDraft.
They do NOT enter the published bank (Content Engine / TP-21 owns ingest).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from ailos_domain.ai.models import ProposalStatus
from ailos_domain.ai.orchestrator import (
    EVENT_AI_PROPOSAL_COMMITTED,
    AIOrchestrator,
)
from ailos_domain.ai.registry import AICapability, AIRole
from ailos_domain.tutor.bank import PublishedQuestionBank
from ailos_domain.tutor.errors import ExaminerError
from ailos_domain.tutor.models import ExaminerResult


@dataclass
class ExaminerService:
    """AI_ARCHITECTURE §2.3 — objective items prefer bank; AI draft must validate."""

    orch: AIOrchestrator
    bank: PublishedQuestionBank

    def select_or_draft(
        self,
        *,
        student_id: UUID,
        knowledge_point_ids: Sequence[str],
        competency: str = "apply",
        difficulty: str | None = None,
        occurred_at: datetime | None = None,
        state_diff_snapshot_id: str | None = None,
        commit_ai_draft: bool = True,
    ) -> ExaminerResult:
        kps = tuple(str(k) for k in knowledge_point_ids)
        if not kps:
            raise ExaminerError("knowledge_point_ids required for Examiner")
        if not competency.strip():
            raise ExaminerError("competency required")

        published = self.bank.find_published(
            knowledge_point_ids=kps,
            competency=competency,
        )
        if published is not None:
            return ExaminerResult(
                student_id=student_id,
                source="bank",
                question=published,
                draft=None,
                proposal=None,
                committed=False,
                events=(),
                rejected=False,
            )

        prompt = {
            "knowledge_point_ids": list(kps),
            "competency": competency,
            "difficulty": difficulty,
            "intent": "generate_question_draft",
        }
        result = self.orch.interact(
            student_id=student_id,
            role=AIRole.EXAMINER.value,
            capability=AICapability.GENERATING.value,
            prompt=prompt,
            occurred_at=occurred_at,
            state_diff_snapshot_id=state_diff_snapshot_id,
        )
        if result.rejected or result.proposal is None:
            return ExaminerResult(
                student_id=student_id,
                source="ai_draft",
                question=None,
                draft=None,
                proposal=result.proposal,
                committed=False,
                events=result.events,
                rejected=True,
                reason=result.rejection_reason,
            )

        proposal = result.proposal
        events = list(result.events)
        committed_flag = False
        draft = proposal.content_draft

        if commit_ai_draft:
            # Sole AI→command path (TP-18). Parks draft; does not publish.
            proposal, _cmd, commit_evt = self.orch.commit_proposal(
                proposal.proposal_id,
                domain_command_type="ParkContentDraft",
                domain_payload={
                    "draft": draft.to_dict() if draft else dict(proposal.payload),
                    "knowledge_point_ids": list(kps),
                    "competency": competency,
                    "pipeline_status": "pending_content_pipeline",
                },
                occurred_at=occurred_at,
            )
            events.append(commit_evt)
            committed_flag = True
            assert commit_evt.event_type == EVENT_AI_PROPOSAL_COMMITTED
            assert proposal.status == ProposalStatus.COMMITTED.value

        return ExaminerResult(
            student_id=student_id,
            source="ai_draft",
            question=None,
            draft=draft,
            proposal=proposal,
            committed=committed_flag,
            events=tuple(events),
            rejected=False,
        )
