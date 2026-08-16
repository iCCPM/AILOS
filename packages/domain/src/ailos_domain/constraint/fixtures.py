"""Golden Twin fixtures for Constraint Engine (CONSTRAINT_MODEL §8 / T-TOC1)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID

from ailos_domain.constraint.inputs import (
    AttentionSignal,
    ConstraintTwinInput,
    ForgettingSignal,
    MotivationSignal,
)
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning.chain import build_critical_chain
from ailos_domain.planning.fixtures import unmastered_display_mastery_for_quad_path
from ailos_domain.planning.models import CriticalLearningChain

# Stable ids aligned with web twin_state mock where useful.
GOLDEN_GOAL_ID = UUID("44444444-4444-4444-8444-444444444401")
GOLDEN_TWIN_VERSION = "twin:v1:2026-08-16T12:00:00Z"
GOLDEN_AS_OF = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
GOLDEN_EXAM_DATE = date(2026, 9, 15)  # ~30 days → Urgency base ≈ 0.667
GOLDEN_HORIZON_DAYS = 90.0
GOLDEN_FORGETTING_KP = "ALG-QUAD-L4-disc"
GOLDEN_DOMAIN_IDS: tuple[str, ...] = ("FUN-QUAD",)

# Expected Drum after identify (pinned for T-TOC1).
GOLDEN_DRUM_CONSTRAINT_ID = f"cstr-forgetting-{GOLDEN_FORGETTING_KP}"


def golden_display_mastery() -> dict[str, float]:
    """On-chain medium gaps + one off-chain high gap (GEO-TRI-like) for Dep test.

    Chain nodes kept partially unresolved so build_critical_chain succeeds.
    ALG-QUAD-L4-disc forgetting is separate from L2 mastery.
    """
    mastery = unmastered_display_mastery_for_quad_path(
        mastered_extra={
            "ALG-EXP": 0.55,
            "ALG-MUL": 0.55,
            "ALG-FAC": 0.50,  # medium on-chain gap
            "ALG-QUAD": 0.55,
            "GEO-COORD": 0.95,
            "FUN-LIN": 0.95,
            "FUN-QUAD": 0.45,
            # Off-chain high gap — must not beat on-chain via Dep=0.2
            "STP-DATA": 0.0,
        }
    )
    return mastery


def golden_forgetting_signals() -> tuple[ForgettingSignal, ...]:
    return (
        ForgettingSignal(
            knowledge_point_id=GOLDEN_FORGETTING_KP,
            retrievability=0.15,
            due=True,
            fsrs_due_at=GOLDEN_AS_OF,
        ),
    )


def golden_twin_input(*, broken_drum: bool = False) -> ConstraintTwinInput:
    """Golden Twin input. ``broken_drum=True`` clears forgetting so Drum moves."""
    forgetting = () if broken_drum else golden_forgetting_signals()
    red = frozenset() if broken_drum else frozenset({GOLDEN_FORGETTING_KP})
    return ConstraintTwinInput(
        student_id=STUDENT_A_ID,
        twin_version=GOLDEN_TWIN_VERSION,
        as_of=GOLDEN_AS_OF,
        goal_id=GOLDEN_GOAL_ID,
        goal_domain_ids=GOLDEN_DOMAIN_IDS,
        display_mastery=golden_display_mastery(),
        exam_date=GOLDEN_EXAM_DATE,
        horizon_days=GOLDEN_HORIZON_DAYS,
        forgetting=forgetting,
        available_minutes=10_000.0,  # no Time Drum
        attention=AttentionSignal(),
        motivation=MotivationSignal(),
        exam_id="exam:shenzhen-zhongkao-fixture",
        forgetting_red_ids=red,
    )


def golden_chain() -> CriticalLearningChain:
    graph = load_sz_junior_math_graph()
    return build_critical_chain(
        graph,
        GOLDEN_DOMAIN_IDS,
        display_mastery=golden_display_mastery(),
        forgetting_red_ids=frozenset({GOLDEN_FORGETTING_KP}),
    )


def no_goal_twin_input() -> ConstraintTwinInput:
    return ConstraintTwinInput(
        student_id=STUDENT_A_ID,
        twin_version=GOLDEN_TWIN_VERSION,
        as_of=GOLDEN_AS_OF,
        goal_id=None,
        goal_domain_ids=(),
        display_mastery=golden_display_mastery(),
        exam_date=GOLDEN_EXAM_DATE,
        forgetting=golden_forgetting_signals(),
    )


def off_chain_high_gap_twin() -> ConstraintTwinInput:
    """Explicit Dep comparison case: STP-DATA gap=1.0 off-chain vs chain medium."""
    return golden_twin_input()
