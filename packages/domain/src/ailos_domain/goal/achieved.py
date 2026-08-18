"""Deterministic Goal Achieved evaluation — STATE_MACHINES §1/§8.

Rules (no LLM, no TaskCompleted counting path):
1. All tasks Completed alone MUST NOT yield Achieved (reverse AC).
2. Require committed summative Evidence covering objectives.
3. Each objective KP must meet mastery_threshold on p_know / display_mastery.
4. TransferCorrect ≥1 when objective.require_transfer or success_criteria flag.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from ailos_domain.evidence.models import Evidence, EvidenceStatus
from ailos_domain.evidence.weights import EvidenceType
from ailos_domain.goal.models import LearningGoal, LearningObjective

# Mastery metric keys aligned with TP-09/10 read model (not Task counts).
MASTERY_METRIC_P_KNOW = "p_know"
MASTERY_METRIC_DISPLAY = "display_mastery"
DEFAULT_MASTERY_METRIC = MASTERY_METRIC_DISPLAY

_SUMMATIVE_TYPES: frozenset[str] = frozenset(
    {
        EvidenceType.INDEPENDENT_CORRECT.value,
        EvidenceType.SPACED_CORRECT.value,
        EvidenceType.TRANSFER_CORRECT.value,
        EvidenceType.APPLICATION_SUCCESS.value,
        EvidenceType.VARIANT_CORRECT.value,
        EvidenceType.EXPLANATION_ADEQUATE.value,
    }
)


class MasteryReading(Protocol):
    """Minimal TP-09/10 read surface for Achieved gates."""

    @property
    def p_know(self) -> float: ...

    @property
    def display_mastery(self) -> float: ...


@dataclass(frozen=True, slots=True)
class AchievedEvaluation:
    may_achieve: bool
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {"may_achieve": self.may_achieve, "reasons": list(self.reasons)}


def is_summative_evidence(evidence: Evidence) -> bool:
    """Summative = committed + (purpose tag or strong independent types)."""
    if evidence.status != EvidenceStatus.COMMITTED.value:
        return False
    purpose = evidence.validity.get("assessment_purpose")
    if purpose == "formative":
        return False
    if purpose == "summative":
        return True
    return evidence.type in _SUMMATIVE_TYPES


def _metric_value(reading: MasteryReading, metric: str) -> float:
    if metric == MASTERY_METRIC_P_KNOW:
        return float(reading.p_know)
    if metric == MASTERY_METRIC_DISPLAY:
        return float(reading.display_mastery)
    raise ValueError(f"unknown mastery metric {metric!r}")


def _transfer_required(goal: LearningGoal, objectives: Sequence[LearningObjective]) -> bool:
    flag = goal.success_criteria.get("require_transfer")
    if flag is True:
        return True
    if flag is False:
        return False
    return any(o.require_transfer for o in objectives)


def evaluate_achieved(
    goal: LearningGoal,
    *,
    committed_evidence: Sequence[Evidence],
    mastery_by_kp: Mapping[str, MasteryReading],
    all_tasks_completed: bool = False,
    mastery_metric: str | None = None,
) -> AchievedEvaluation:
    """Deterministic Achieved gate. Task completion is never sufficient alone."""
    reasons: list[str] = []
    objectives = goal.objectives
    metric = mastery_metric or str(
        goal.success_criteria.get("mastery_metric", DEFAULT_MASTERY_METRIC)
    )

    if not objectives:
        reasons.append("no_objectives")
        return AchievedEvaluation(False, tuple(reasons))

    summative = [e for e in committed_evidence if is_summative_evidence(e)]
    has_summative = bool(summative)
    if not has_summative:
        reasons.append("missing_summative_evidence")

    mastery_ok = True
    for obj in objectives:
        for kp in obj.knowledge_point_ids:
            reading = mastery_by_kp.get(kp)
            if reading is None:
                mastery_ok = False
                reasons.append(f"missing_mastery:{kp}")
                continue
            value = _metric_value(reading, metric)
            if value < obj.mastery_threshold:
                mastery_ok = False
                reasons.append(
                    f"below_threshold:{kp}:{metric}={value:.4f}<{obj.mastery_threshold:.4f}"
                )

    transfer_ok = True
    if _transfer_required(goal, objectives):
        transfer_hits = [
            e
            for e in committed_evidence
            if e.status == EvidenceStatus.COMMITTED.value
            and e.type == EvidenceType.TRANSFER_CORRECT.value
        ]
        if not transfer_hits:
            transfer_ok = False
            reasons.append("missing_transfer_evidence")

    # Explicit reverse gate: tasks-only must never pass (STATE_MACHINES §8).
    if all_tasks_completed and not (has_summative and mastery_ok and transfer_ok):
        if "tasks_completed_insufficient" not in reasons:
            reasons.append("tasks_completed_insufficient")

    may = has_summative and mastery_ok and transfer_ok
    if may:
        return AchievedEvaluation(True, ("criteria_met",))
    # Deduplicate while preserving order
    seen: set[str] = set()
    ordered: list[str] = []
    for r in reasons:
        if r not in seen:
            seen.add(r)
            ordered.append(r)
    return AchievedEvaluation(False, tuple(ordered))
