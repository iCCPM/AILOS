"""Assemble plan items + TP-12 SchedulingRequest from chain/buffers/recall."""

from __future__ import annotations

from collections.abc import Sequence

from ailos_domain.emotion.load_reduction import LoadReductionPolicy, scale_minutes
from ailos_domain.planning.models import (
    BufferKind,
    CriticalLearningChain,
    PlanBuffers,
    PlanItem,
)
from ailos_domain.planning.recall import DueRecallCard
from ailos_domain.planning.school_priority import (
    SchoolPriorityDecision,
    allows_system_new_lesson,
)
from ailos_domain.time.occupancy import DeclaredSchoolOccupancy
from ailos_domain.time.profile import DeclaredWindow, TimeProfile
from ailos_domain.time.schedule import (
    BufferPlaceholderInterval,
    ScheduleItemKind,
    ScheduleTask,
    SchedulingRequest,
)


def build_plan_items(
    chain: CriticalLearningChain,
    buffers: PlanBuffers,
    *,
    due_cards: Sequence[DueRecallCard] = (),
    school: SchoolPriorityDecision | None = None,
    exam_related_kp_ids: frozenset[str] | set[str] = frozenset(),
    node_durations: dict[str, int] | None = None,
    include_chain_learn: bool = True,
    load_reduction: LoadReductionPolicy | None = None,
    hard_l4_ids: frozenset[str] | set[str] = frozenset(),
) -> tuple[PlanItem, ...]:
    """Build items: school homework (rank 2), Recall, chain (if allowed), buffers.

    When due queue non-empty (T-P7) or exam 48h / homework due (SCHOOL §3),
    ChainLearn is suppressed unless KP is exam-related (exam window only).

    TP-24 Emotion load reduction (anxiety/frustration ≥ 0.7): shorten sessions,
    prefer Rest, ban hard L4 ChainLearn — without changing school/recall priority.
    """
    durations = node_durations or {}
    items: list[PlanItem] = []
    recall_blocks_new = len(due_cards) > 0
    school_blocks_new = bool(school and school.suppress_unrelated_new_lessons)
    lr = load_reduction
    session_scale = float(lr.session_scale) if lr and lr.active else 1.0
    ban_hard = bool(lr and lr.active and lr.ban_hard_l4_chain_learn)
    hard = frozenset(hard_l4_ids)

    # 0) School homework — SCHOOL_CONTEXT §3 rank 2 (before forgetting Recall).
    if school and school.homework_due_or_imminent:
        hw = school.nearest_homework
        hw_id = hw.occupancy_id if hw else "school:homework"
        items.append(
            PlanItem(
                item_id=hw_id,
                kind=ScheduleItemKind.BUFFER_PROTECT,
                duration_minutes=scale_minutes(30, session_scale),
                knowledge_point_ids=(),
                buffer_kind=None,
                suppresses_new_lesson=True,
                label="校内作业（优先）",
            )
        )

    # 1) Due Recall — buffer action (Review/Forgetting); priority unchanged under LR.
    for i, card in enumerate(due_cards):
        items.append(
            PlanItem(
                item_id=f"recall:{card.knowledge_point_id}:{i}",
                kind=ScheduleItemKind.RECALL,
                duration_minutes=scale_minutes(card.estimated_minutes, session_scale),
                knowledge_point_ids=(card.knowledge_point_id,),
                buffer_kind=BufferKind.FORGETTING,
                suppresses_new_lesson=True,
                label="FSRS due Recall",
            )
        )

    # 1b) Emotion load reduction — Rest (does not replace school/recall gates).
    if lr and lr.active and lr.prefer_recall_rest:
        items.append(
            PlanItem(
                item_id="emotion:rest:load_reduction",
                kind=ScheduleItemKind.REST,
                duration_minutes=scale_minutes(15, session_scale),
                knowledge_point_ids=(),
                label="Emotion load reduction Rest",
            )
        )

    # 2) ChainLearn — only when not suppressed (school/recall first; then hard L4 ban).
    prev_id: str | None = None
    if include_chain_learn:
        for idx, nid in enumerate(chain.node_ids):
            allow = True
            if recall_blocks_new:
                allow = False
            if school_blocks_new and school is not None:
                allow = allows_system_new_lesson(
                    school,
                    knowledge_point_id=nid,
                    exam_related_kp_ids=exam_related_kp_ids,
                )
            if ban_hard and nid in hard:
                allow = False
            if not allow:
                continue
            minutes = scale_minutes(int(durations.get(nid, 30)), session_scale)
            item_id = f"chain:{nid}:{idx}"
            items.append(
                PlanItem(
                    item_id=item_id,
                    kind=ScheduleItemKind.CHAIN_LEARN,
                    duration_minutes=max(1, minutes),
                    knowledge_point_ids=(nid,),
                    predecessors=(prev_id,) if prev_id else (),
                    is_drum=False,
                    label="Critical-chain learn",
                )
            )
            prev_id = item_id

    # 3) Exam Reassess buffer action
    if buffers.exam.allocated_minutes > 0:
        items.append(
            PlanItem(
                item_id="buffer:exam:reassess",
                kind=ScheduleItemKind.REASSESS,
                duration_minutes=scale_minutes(
                    min(buffers.exam.allocated_minutes, 45), session_scale
                ),
                knowledge_point_ids=tuple(chain.target_ids)[:1] or tuple(chain.node_ids[:1]),
                buffer_kind=BufferKind.EXAM,
                label="Exam Buffer Reassess",
            )
        )

    # 4) BufferProtect placeholders (concentrated safety — not free practice).
    # Split into chunks so each block can fit a single availability window (TP-12).
    chunk_cap = 60
    for buf in buffers.as_tuple():
        if buf.allocated_minutes <= 0:
            continue
        if buf.kind == BufferKind.EXAM and any(
            i.item_id == "buffer:exam:reassess" for i in items
        ):
            leftover = buf.allocated_minutes - min(buf.allocated_minutes, 45)
            if leftover <= 0:
                continue
            minutes = leftover
        else:
            minutes = buf.allocated_minutes
        remaining = max(1, minutes)
        part = 0
        while remaining > 0:
            piece = min(chunk_cap, remaining)
            items.append(
                PlanItem(
                    item_id=f"buffer:{buf.kind.value}:protect:{part}",
                    kind=ScheduleItemKind.BUFFER_PROTECT,
                    duration_minutes=piece,
                    knowledge_point_ids=(),
                    buffer_kind=buf.kind,
                    label=buf.label,
                )
            )
            remaining -= piece
            part += 1

    return tuple(items)


def to_scheduling_request(
    *,
    time_profile: TimeProfile,
    items: Sequence[PlanItem],
    available_windows: Sequence[DeclaredWindow],
    school_occupancy: Sequence[DeclaredSchoolOccupancy] = (),
) -> SchedulingRequest:
    """Map plan items → TP-12 SchedulingRequest. OR-Tools only loads windows."""
    tasks: list[ScheduleTask] = []
    buffer_placeholders: list[BufferPlaceholderInterval] = []
    work_ids: set[str] = set()

    for item in items:
        if item.kind == ScheduleItemKind.BUFFER_PROTECT:
            buffer_placeholders.append(
                BufferPlaceholderInterval(
                    buffer_id=item.item_id,
                    duration_minutes=item.duration_minutes,
                    is_red=False,
                    label=item.label,
                )
            )
            continue
        tasks.append(
            ScheduleTask(
                task_id=item.item_id,
                duration_minutes=item.duration_minutes,
                kind=item.kind,
                knowledge_point_ids=item.knowledge_point_ids,
                predecessors=item.predecessors,
                is_drum=item.is_drum,
            )
        )
        work_ids.add(item.item_id)

    return SchedulingRequest(
        time_profile=time_profile,
        tasks=tuple(tasks),
        chain_task_ids=frozenset(work_ids),
        available_windows=tuple(available_windows),
        school_occupancy=tuple(school_occupancy),
        buffer_placeholders=tuple(buffer_placeholders),
    )
