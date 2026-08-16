"""Mistake aggregate — lifecycle, taxonomy, Resolved gate, Recurring (TP-17)."""

from ailos_domain.mistake.errors import (
    IllegalMistakeTransition,
    MistakeClassificationError,
    MistakeError,
    MistakeResolutionRejected,
    MistakeScheduleError,
)
from ailos_domain.mistake.models import (
    Mistake,
    MistakeRegistry,
    MistakeState,
    RootFamilyAudit,
    new_mistake_id,
)
from ailos_domain.mistake.ocr import MistakeOcrOutcome, apply_mistake_ocr
from ailos_domain.mistake.recurring import (
    RECURRING_WINDOW_DAYS,
    REPEAT_ERROR_THRESHOLD,
    RecurringDecision,
    WasteRepeatErrorMark,
    conceptual_diagnosis_plan_items,
    evaluate_recurring_escalation,
    plan_has_conceptual_diagnosis,
)
from ailos_domain.mistake.resolution import (
    ResolutionCheck,
    assert_may_resolve,
    evaluate_resolution,
    has_open_recurring_same_family,
)
from ailos_domain.mistake.schedule import (
    SpacedReassessmentSchedule,
    due_met,
    schedule_spaced_reassessment,
)
from ailos_domain.mistake.service import (
    EVENT_MISTAKE_CLASSIFIED,
    EVENT_MISTAKE_CREATED,
    EVENT_MISTAKE_REOPENED,
    EVENT_MISTAKE_RESOLVED,
    MISTAKE_EVENT_TYPES,
    MistakeService,
)
from ailos_domain.mistake.state_machine import (
    allowed_targets,
    allowed_transitions,
    assert_transition,
)
from ailos_domain.mistake.taxonomy import (
    CLASSIFY_CONFIDENCE_THRESHOLD,
    ERROR_TYPES,
    ROOT_FAMILIES,
    ErrorType,
    RootFamily,
    assert_careless_requires_l4,
    derive_root_family,
    parse_error_type,
    resolve_root_family,
)
from ailos_domain.mistake.variant import VariantSelection, select_variant_for_mistake

__all__ = [
    "CLASSIFY_CONFIDENCE_THRESHOLD",
    "ERROR_TYPES",
    "EVENT_MISTAKE_CLASSIFIED",
    "EVENT_MISTAKE_CREATED",
    "EVENT_MISTAKE_REOPENED",
    "EVENT_MISTAKE_RESOLVED",
    "MISTAKE_EVENT_TYPES",
    "RECURRING_WINDOW_DAYS",
    "REPEAT_ERROR_THRESHOLD",
    "ROOT_FAMILIES",
    "ErrorType",
    "IllegalMistakeTransition",
    "Mistake",
    "MistakeClassificationError",
    "MistakeError",
    "MistakeOcrOutcome",
    "MistakeRegistry",
    "MistakeResolutionRejected",
    "MistakeScheduleError",
    "MistakeService",
    "MistakeState",
    "RecurringDecision",
    "ResolutionCheck",
    "RootFamily",
    "RootFamilyAudit",
    "SpacedReassessmentSchedule",
    "VariantSelection",
    "WasteRepeatErrorMark",
    "allowed_targets",
    "allowed_transitions",
    "apply_mistake_ocr",
    "assert_careless_requires_l4",
    "assert_may_resolve",
    "assert_transition",
    "conceptual_diagnosis_plan_items",
    "derive_root_family",
    "due_met",
    "evaluate_recurring_escalation",
    "evaluate_resolution",
    "has_open_recurring_same_family",
    "new_mistake_id",
    "parse_error_type",
    "plan_has_conceptual_diagnosis",
    "resolve_root_family",
    "schedule_spaced_reassessment",
    "select_variant_for_mistake",
]
