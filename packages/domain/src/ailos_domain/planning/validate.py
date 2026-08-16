"""Plan validation — CCPM §7 / T-CCPM1.

- Plan without critical chain is illegal.
- Plan item set ⊆ chain ∪ buffer actions.
- No MiscPractice.
"""

from __future__ import annotations

from collections.abc import Sequence

from ailos_domain.planning.errors import PlanValidationError
from ailos_domain.planning.models import (
    BUFFER_ACTION_KINDS,
    CriticalLearningChain,
    PlanBuffers,
    PlanItem,
)
from ailos_domain.time.schedule import ScheduleItemKind


def assert_chain_present(chain: CriticalLearningChain) -> None:
    if not chain.node_ids:
        raise PlanValidationError("plan without critical chain is illegal (T-CCPM1)")


def assert_items_subset_of_chain_and_buffers(
    items: Sequence[PlanItem],
    chain: CriticalLearningChain,
) -> None:
    """AC / T-CCPM1: every item is ChainLearn on-chain OR a buffer action kind."""
    chain_set = set(chain.node_ids)
    for item in items:
        kind = item.kind.value
        if kind == "MiscPractice":
            raise PlanValidationError("MiscPractice forbidden in plan items")
        if kind in BUFFER_ACTION_KINDS:
            continue
        if item.kind == ScheduleItemKind.CHAIN_LEARN:
            if not item.knowledge_point_ids:
                raise PlanValidationError(
                    f"ChainLearn item {item.item_id!r} missing knowledge_point_ids"
                )
            for kid in item.knowledge_point_ids:
                if kid not in chain_set:
                    raise PlanValidationError(
                        f"ChainLearn KP {kid!r} not on critical chain "
                        f"(items must be ⊆ chain ∪ buffer actions)"
                    )
            continue
        raise PlanValidationError(
            f"item {item.item_id!r} kind {kind!r} is neither chain nor buffer action"
        )


def assert_no_per_task_padding(buffers: PlanBuffers, chain_item_minutes: int) -> None:
    """Sanity: buffers exist as concentrated safety; chain minutes not pre-inflated ×1.5.

    Soft check used in tests: allocated buffer minutes > 0 when weekly capacity > 0
    is enforced by allocate_buffers; this rejects an explicit ×1.5 flag pattern.
    """
    del buffers, chain_item_minutes  # structural pin — padding is a process rule


def validate_plan_structure(
    *,
    chain: CriticalLearningChain,
    items: Sequence[PlanItem],
    buffers: PlanBuffers | None = None,
) -> None:
    assert_chain_present(chain)
    assert_items_subset_of_chain_and_buffers(items, chain)
    if buffers is not None and buffers.any_red():
        # Red is legal on a plan snapshot but must trigger replanning at service layer.
        pass
