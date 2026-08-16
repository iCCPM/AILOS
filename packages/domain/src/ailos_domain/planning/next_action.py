"""Project CCPM plan items → Twin / Today NextActionDecision (TP-20).

Red buffer / Forgetting Drum must not surface unrelated ChainLearn as Next Action.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ailos_domain.constraint.models import ConstraintInstance, NextActionHint
from ailos_domain.planning.models import PlanBuffers, PlanItem
from ailos_domain.time.schedule import ScheduleItemKind

# Student-facing titles (PRODUCT_MODEL §7a — no raw enum dump).
_KIND_TITLE_ZH: dict[str, str] = {
    ScheduleItemKind.RECALL.value: "先复习",
    ScheduleItemKind.CHAIN_LEARN.value: "接着学",
    ScheduleItemKind.REASSESS.value: "再评一次",
    ScheduleItemKind.BUFFER_PROTECT.value: "守住缓冲",
    ScheduleItemKind.REST.value: "先休息一下",
}

_HINT_TITLE_ZH: dict[str, str] = {
    "set_goal": "先设定目标",
    "rest": "先休息一下",
    "recall": "先复习",
    "elevate": "先调整时间",
    "exploit": "先攻当前重点",
}

# LearningTask-aligned type strings for NextActionDecision.type
_KIND_TO_TASK_TYPE: dict[str, str] = {
    ScheduleItemKind.RECALL.value: "Recall",
    ScheduleItemKind.CHAIN_LEARN.value: "New",
    ScheduleItemKind.REASSESS.value: "Reassessment",
    ScheduleItemKind.BUFFER_PROTECT.value: "Recall",
    ScheduleItemKind.REST.value: "Rest",
}


def any_red_buffer(buffers: PlanBuffers | None) -> bool:
    return bool(buffers and buffers.any_red())


def select_plan_item_for_next_action(
    items: Sequence[PlanItem],
    *,
    buffers: PlanBuffers | None = None,
    suppress_new_on_red: bool = True,
) -> PlanItem | None:
    """Pick first actionable item; red buffer skips unrelated ChainLearn (AC)."""
    red = suppress_new_on_red and any_red_buffer(buffers)
    for item in items:
        if red and item.kind == ScheduleItemKind.CHAIN_LEARN:
            continue
        return item
    return None


def project_next_action_decision(
    items: Sequence[PlanItem],
    *,
    buffers: PlanBuffers | None = None,
    drum: ConstraintInstance | None = None,
    hint: NextActionHint | None = None,
    suppress_new_on_red: bool = True,
) -> dict[str, Any] | None:
    """Shape matches packages/contracts NextActionDecision."""
    item = select_plan_item_for_next_action(
        items, buffers=buffers, suppress_new_on_red=suppress_new_on_red
    )
    if item is not None:
        kind = item.kind.value
        kps = list(item.knowledge_point_ids)
        is_school_hw = str(item.item_id).startswith("homework:") or item.label == (
            "校内作业（优先）"
        )
        if is_school_hw:
            title = "先完成校内作业"
            rationale = item.label or "学校作业优先于系统新课"
            task_type = "Homework"
        else:
            title_prefix = _KIND_TITLE_ZH.get(kind, "下一步")
            kp_label = kps[0] if kps else "当前重点"
            title = f"{title_prefix}「{kp_label}」" if kps else title_prefix
            rationale = item.label or (
                f"Drum={drum.type.value}" if drum and drum.is_drum else "按 CCPM 计划执行"
            )
            task_type = _KIND_TO_TASK_TYPE.get(kind, kind)
        if any_red_buffer(buffers) and kind != ScheduleItemKind.CHAIN_LEARN.value:
            if not is_school_hw:
                rationale = f"红缓冲优先回看，不推无关新课。{rationale}"
        return {
            "type": task_type,
            "knowledge_point_ids": kps,
            "estimated_minutes": int(item.duration_minutes),
            "plan_item_id": item.item_id,
            "title": title,
            "rationale": rationale,
        }

    if hint is not None:
        action = hint.action
        return {
            "type": action,
            "knowledge_point_ids": [hint.target_ref] if hint.target_ref else [],
            "estimated_minutes": 10,
            "plan_item_id": None,
            "title": _HINT_TITLE_ZH.get(action, "下一步"),
            "rationale": hint.rationale,
        }
    return None


def buffer_summaries_for_twin(buffers: PlanBuffers) -> list[dict[str, Any]]:
    """LearningBufferSummary — PascalCase buffer_type/color for Twin UX."""

    def _one(alloc: Any) -> dict[str, Any]:
        kind = alloc.kind.value
        color = alloc.color.value
        return {
            "buffer_type": kind[:1].upper() + kind[1:],
            "consumption_ratio": round(float(alloc.consumption_ratio), 4),
            "color": color[:1].upper() + color[1:],
            "planned_mastery": float(alloc.planned_mastery or 0.0),
            "actual_mastery": float(alloc.actual_mastery or 0.0),
        }

    return [_one(b) for b in buffers.as_tuple()]
