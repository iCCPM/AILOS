"""Deterministic objective grading + Evidence type classification (TP-15).

Authority:
- DETERMINISTIC_AI_BOUNDARY §1.1 — objective grading = rules (no LLM)
- LEARNING_SCIENCE_BLUEPRINT §3.3 — hint_level≥1 → ScaffoldedCorrect
- LEARNING_SCIENCE_BLUEPRINT §3.2 — summative restricts scaffolds
- DATA_EVIDENCE_STATE_MODEL §3 — CarelessError when rule-confirmed
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from ailos_domain.assessment.errors import AssessmentGradingError
from ailos_domain.assessment.models import (
    CARELESS_RULE_VERSION,
    SUMMATIVE_SCAFFOLD_VIOLATION_FACTOR,
    AssessmentItem,
    AssessmentPurpose,
    ItemKind,
    QuestionAttempt,
)
from ailos_domain.evidence.weights import EvidenceType


def normalize_answer(text: str) -> str:
    """Deterministic normalization for fill-blank compare (rule:v1)."""
    return " ".join(str(text).strip().casefold().split())


def levenshtein(a: str, b: str) -> int:
    """Classic edit distance — used by careless:v1 transcription slip rule."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        for j, cb in enumerate(b, start=1):
            ins = cur[j - 1] + 1
            delete = prev[j] + 1
            sub = prev[j - 1] + (0 if ca == cb else 1)
            cur.append(min(ins, delete, sub))
        prev = cur
    return prev[-1]


def grade_objective_response(item: AssessmentItem, response: str) -> bool:
    """DETERMINISTIC_AI_BOUNDARY §1.1 — objective items graded by rules only."""
    if item.kind is ItemKind.OPEN:
        raise AssessmentGradingError("open items cannot use objective rule grading")
    raw = str(response)
    if item.kind is ItemKind.MULTIPLE_CHOICE:
        # Exact option id match (case-sensitive ids).
        return raw in item.answer_key or normalize_answer(raw) in {
            normalize_answer(k) for k in item.answer_key
        }
    if item.kind is ItemKind.FILL_BLANK:
        norm = normalize_answer(raw)
        return norm in {normalize_answer(k) for k in item.answer_key}
    raise AssessmentGradingError(f"unsupported item kind {item.kind!r}")


def is_careless_error(
    item: AssessmentItem,
    response: str,
    *,
    is_correct: bool,
) -> bool:
    """CarelessError rule ``careless:v1`` (DATA_EVIDENCE §3 — rule-confirmed only).

    Incorrect attempts classify as CarelessError when ANY holds:

    1. **Slip distractor (MC):** selected option has ``option_meta[id].slip is True``.
       Rationale: authored near-miss distractors model BKT slip, not knowledge gap.
    2. **Transcription slip (fill_blank):** normalized response has Levenshtein
       distance ≤ 1 vs any accepted key, and both strings length ≥ 2.
       Rationale: single-edit typo adjacent to correct answer = careless, not Failure.

    Otherwise incorrect → Failure. Correct answers never use this path.
    """
    if is_correct:
        return False
    if item.kind is ItemKind.MULTIPLE_CHOICE:
        meta = item.option_meta.get(response) or item.option_meta.get(
            normalize_answer(response)
        )
        if isinstance(meta, Mapping) and meta.get("slip") is True:
            return True
        return False
    if item.kind is ItemKind.FILL_BLANK:
        norm = normalize_answer(response)
        if len(norm) < 2:
            return False
        for key in item.answer_key:
            kn = normalize_answer(key)
            if len(kn) < 2:
                continue
            if levenshtein(norm, kn) <= 1:
                return True
        return False
    return False


def classify_evidence_type(
    *,
    is_correct: bool,
    hint_level: int,
    item: AssessmentItem,
    response: str,
) -> str:
    """Map attempt outcome → EvidenceType (Blueprint §3.3 scaffold rule).

    - correct + hint_level == 0 → IndependentCorrect
    - correct + hint_level ≥ 1 → ScaffoldedCorrect (IndependentCorrect unavailable)
    - incorrect + careless:v1 → CarelessError
    - incorrect otherwise → Failure
    """
    if hint_level < 0:
        raise AssessmentGradingError("hint_level must be >= 0")
    if is_correct:
        if hint_level >= 1:
            return EvidenceType.SCAFFOLDED_CORRECT.value
        return EvidenceType.INDEPENDENT_CORRECT.value
    if is_careless_error(item, response, is_correct=False):
        return EvidenceType.CARELESS_ERROR.value
    return EvidenceType.FAILURE.value


@dataclass(frozen=True, slots=True)
class GradedAttempt:
    attempt: QuestionAttempt
    evidence_type: str
    assessment_purpose: str
    validity: Mapping[str, Any]


def build_attempt(
    *,
    item: AssessmentItem,
    response: str,
    hint_level: int,
    purpose: AssessmentPurpose,
    allowed_scaffold: int,
    elapsed_ms: int = 0,
    attempt_id: UUID | None = None,
    # Open / Hybrid only: AI-proposed correctness (not committed by itself).
    hybrid_proposed_correct: bool | None = None,
) -> GradedAttempt:
    """Grade one attempt and attach validity (incl. assessment_purpose for TP-11)."""
    if hint_level > item.max_hint_level:
        raise AssessmentGradingError(
            f"hint_level {hint_level} exceeds item max_hint_level {item.max_hint_level}"
        )

    scaffold_violation = hint_level > allowed_scaffold
    weight_factor = 1.0
    if scaffold_violation and purpose is AssessmentPurpose.SUMMATIVE:
        # STATE_MACHINES §3: summative default scaffold 0; violation → Attempt 降权.
        weight_factor = SUMMATIVE_SCAFFOLD_VIOLATION_FACTOR

    if item.kind is ItemKind.OPEN:
        if hybrid_proposed_correct is None:
            raise AssessmentGradingError(
                "open items require hybrid_proposed_correct (AI propose only; "
                "commit stays with rule service — DETERMINISTIC_AI_BOUNDARY §1.3)"
            )
        is_correct = bool(hybrid_proposed_correct)
        grading_mode = "hybrid_proposed"
    else:
        is_correct = grade_objective_response(item, response)
        grading_mode = "rule"

    evidence_type = classify_evidence_type(
        is_correct=is_correct,
        hint_level=hint_level,
        item=item,
        response=response,
    )

    validity: dict[str, Any] = {
        # TP-11 Achieved / is_summative_evidence depends on this key.
        "assessment_purpose": purpose.value,
        "hint_level": hint_level,
        "allowed_scaffold": allowed_scaffold,
        "scaffold_violation": scaffold_violation,
        "attempt_weight_factor": weight_factor,
        "grading_mode": grading_mode,
        "item_kind": item.kind.value,
        "independent": hint_level == 0 and is_correct,
        "careless_rule": CARELESS_RULE_VERSION,
    }
    if scaffold_violation:
        validity["scaffold_policy"] = "summative_default_zero" if (
            purpose is AssessmentPurpose.SUMMATIVE
        ) else "exceeded_allowed_scaffold"

    attempt = QuestionAttempt(
        attempt_id=attempt_id or uuid4(),
        item_id=item.item_id,
        response=response,
        hint_level=hint_level,
        elapsed_ms=elapsed_ms,
        is_correct=is_correct,
        evidence_type=evidence_type,
        grading_mode=grading_mode,
        scaffold_violation=scaffold_violation,
        attempt_weight_factor=weight_factor,
        validity_notes=validity,
    )
    return GradedAttempt(
        attempt=attempt,
        evidence_type=evidence_type,
        assessment_purpose=purpose.value,
        validity=validity,
    )
