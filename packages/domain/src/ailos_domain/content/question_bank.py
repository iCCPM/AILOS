"""Question bank read model — ContentItem + KP chain + attempt summary.

Browse/filter surface for Settings「题库」. Field names align with
DATABASE_SCHEMA §4 (content_item / question) + assessment elapsed_ms.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ailos_domain.content.models import (
    ContentItem,
    ContentItemStore,
    PipelineStatus,
    QuestionProjection,
)
from ailos_domain.knowledge.graph import KnowledgeGraph
from ailos_domain.knowledge.models import KnowledgePoint

# Inventory buckets for operator UI (not pipeline_status itself).
INVENTORY_PENDING = "pending"  # 采集完待入库 / 流水线中
INVENTORY_PUBLISHED = "published"  # 已入库（可选题）
INVENTORY_REJECTED = "rejected"

_REJECTED_STATUSES = frozenset(
    {
        PipelineStatus.REJECTED.value,
        PipelineStatus.REVIEW_FAILED.value,
        PipelineStatus.DUPLICATE_REJECTED.value,
    }
)


@dataclass(frozen=True, slots=True)
class AttemptSummary:
    """Per-question attempt rollup (DOMAIN QuestionAttempt fields)."""

    attempt_count: int = 0
    correct_count: int = 0
    incorrect_count: int = 0
    last_elapsed_ms: int | None = None
    avg_elapsed_ms: float | None = None
    last_is_correct: bool | None = None
    last_response: str | None = None
    last_hint_level: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt_count": self.attempt_count,
            "correct_count": self.correct_count,
            "incorrect_count": self.incorrect_count,
            "last_elapsed_ms": self.last_elapsed_ms,
            "avg_elapsed_ms": self.avg_elapsed_ms,
            "last_is_correct": self.last_is_correct,
            "last_response": self.last_response,
            "last_hint_level": self.last_hint_level,
        }


def inventory_status_for(item: ContentItem) -> str:
    status = item.pipeline_status.value
    if status == PipelineStatus.PUBLISHED.value:
        return INVENTORY_PUBLISHED
    if status in _REJECTED_STATUSES:
        return INVENTORY_REJECTED
    return INVENTORY_PENDING


def resolve_kp_chain(
    graph: KnowledgeGraph,
    *,
    l2_id: str | None,
    l4_id: str | None,
) -> dict[str, str | None]:
    """Walk KnowledgePoint.parent_id → L1/L2/L3/L4 ids + names."""
    chain: dict[str, str | None] = {
        "l1_id": None,
        "l1_name": None,
        "l2_id": l2_id,
        "l2_name": None,
        "l3_id": None,
        "l3_name": None,
        "l4_id": l4_id,
        "l4_name": None,
    }

    def _apply(node: KnowledgePoint) -> None:
        key_id = f"l{node.level}_id"
        key_name = f"l{node.level}_name"
        chain[key_id] = node.id
        chain[key_name] = node.name

    start_id = l4_id or l2_id
    if not start_id:
        return chain
    seen: set[str] = set()
    current = graph.get_node(start_id)
    while current is not None and current.id not in seen:
        seen.add(current.id)
        _apply(current)
        if not current.parent_id:
            break
        current = graph.get_node(current.parent_id)

    # Ensure L2 from item tag wins when Derived L4 parent is L2.
    if l2_id:
        n2 = graph.get_node(l2_id)
        if n2 is not None:
            chain["l2_id"] = n2.id
            chain["l2_name"] = n2.name
            if n2.parent_id and chain["l1_id"] is None:
                n1 = graph.get_node(n2.parent_id)
                if n1 is not None and n1.level == 1:
                    chain["l1_id"] = n1.id
                    chain["l1_name"] = n1.name
    if l4_id:
        n4 = graph.get_node(l4_id)
        if n4 is not None:
            chain["l4_id"] = n4.id
            chain["l4_name"] = n4.name
    return chain


def _item_kind(item: ContentItem) -> str:
    if item.parsed is None:
        return "unknown"
    kind = item.parsed.spec.get("kind")
    return str(kind) if kind else "unknown"


def _difficulty_band(est: float | None) -> str:
    if est is None:
        return "unknown"
    if est < 0.4:
        return "easy"
    if est < 0.7:
        return "medium"
    return "hard"


def _question_for_item(
    store: ContentItemStore, item: ContentItem
) -> QuestionProjection | None:
    for q in store.questions_published():
        if q.content_item_id == item.id:
            return q
    return None


def build_attempt_summaries(
    attempts: Sequence[Mapping[str, Any]],
) -> dict[str, AttemptSummary]:
    """Roll up attempt dicts keyed by ``content_item_id`` or ``question_id``.

    Expected keys per attempt (subset of QuestionAttempt + link):
    content_item_id?, question_id?, elapsed_ms, is_correct, response?, hint_level?
    """
    buckets: dict[str, list[Mapping[str, Any]]] = {}
    for raw in attempts:
        key = str(raw.get("content_item_id") or raw.get("question_id") or "").strip()
        if not key:
            continue
        buckets.setdefault(key, []).append(raw)

    out: dict[str, AttemptSummary] = {}
    for key, rows in buckets.items():
        elapsed_vals: list[int] = []
        correct = 0
        incorrect = 0
        last = rows[-1]
        for row in rows:
            try:
                elapsed_vals.append(int(row.get("elapsed_ms") or 0))
            except (TypeError, ValueError):
                pass
            flag = row.get("is_correct")
            if flag is True:
                correct += 1
            elif flag is False:
                incorrect += 1
        last_elapsed: int | None
        try:
            last_elapsed = int(last["elapsed_ms"]) if last.get("elapsed_ms") is not None else None
        except (TypeError, ValueError, KeyError):
            last_elapsed = None
        avg = (sum(elapsed_vals) / len(elapsed_vals)) if elapsed_vals else None
        last_correct = last.get("is_correct")
        if last_correct is not None and not isinstance(last_correct, bool):
            last_correct = None
        hint = last.get("hint_level")
        try:
            hint_i = int(hint) if hint is not None else None
        except (TypeError, ValueError):
            hint_i = None
        out[key] = AttemptSummary(
            attempt_count=len(rows),
            correct_count=correct,
            incorrect_count=incorrect,
            last_elapsed_ms=last_elapsed,
            avg_elapsed_ms=avg,
            last_is_correct=last_correct if isinstance(last_correct, bool) else None,
            last_response=str(last["response"]) if last.get("response") is not None else None,
            last_hint_level=hint_i,
        )
    return out


def build_question_bank(
    store: ContentItemStore,
    graph: KnowledgeGraph,
    *,
    attempt_summaries: Mapping[str, AttemptSummary] | None = None,
    inventory_status: str | None = None,
    l1_id: str | None = None,
    l2_id: str | None = None,
    l3_id: str | None = None,
    l4_id: str | None = None,
    item_kind: str | None = None,
    source_layer: str | None = None,
    difficulty_band: str | None = None,
    subject: str | None = None,
    q: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> dict[str, Any]:
    """Build QuestionBankQuery-shaped dict (contracts)."""
    attempts = attempt_summaries or {}
    rows: list[dict[str, Any]] = []
    facet_inventory: dict[str, int] = {}
    facet_kind: dict[str, int] = {}
    facet_source: dict[str, int] = {}
    facet_diff: dict[str, int] = {}
    facet_l2: dict[str, int] = {}

    needle = (q or "").strip().lower()

    for item in store.all_items():
        inv = inventory_status_for(item)
        kind = _item_kind(item)
        band = _difficulty_band(item.difficulty_est)
        facet_inventory[inv] = facet_inventory.get(inv, 0) + 1
        facet_kind[kind] = facet_kind.get(kind, 0) + 1
        facet_source[item.source_layer.value] = (
            facet_source.get(item.source_layer.value, 0) + 1
        )
        facet_diff[band] = facet_diff.get(band, 0) + 1
        if item.l2_id:
            facet_l2[item.l2_id] = facet_l2.get(item.l2_id, 0) + 1

        chain = resolve_kp_chain(graph, l2_id=item.l2_id, l4_id=item.l4_id)
        if inventory_status and inv != inventory_status:
            continue
        if l1_id and chain.get("l1_id") != l1_id:
            continue
        if l2_id and (item.l2_id != l2_id and chain.get("l2_id") != l2_id):
            continue
        if l3_id and chain.get("l3_id") != l3_id:
            continue
        if l4_id and (item.l4_id != l4_id and chain.get("l4_id") != l4_id):
            continue
        if item_kind and kind != item_kind:
            continue
        if source_layer and item.source_layer.value != source_layer:
            continue
        if difficulty_band and band != difficulty_band:
            continue
        if subject and item.subject != subject:
            continue

        question = _question_for_item(store, item)
        stem = (
            (item.parsed.stem if item.parsed else None)
            or (question.stem if question else None)
            or (item.raw_text or "")
        )
        answer = item.parsed.answer if item.parsed else None
        explanation = item.parsed.explanation if item.parsed else None
        options = None
        if item.parsed and isinstance(item.parsed.spec.get("options"), dict):
            options = {str(k): str(v) for k, v in item.parsed.spec["options"].items()}

        if needle:
            hay = " ".join(
                [
                    stem,
                    str(answer or ""),
                    str(item.source_url or ""),
                    str(item.l2_id or ""),
                    str(item.l4_id or ""),
                ]
            ).lower()
            if needle not in hay:
                continue

        summary = (
            attempts.get(str(item.id))
            or (attempts.get(str(question.id)) if question else None)
            or AttemptSummary()
        )

        rows.append(
            {
                "content_item_id": str(item.id),
                "question_id": str(question.id) if question else None,
                "inventory_status": inv,
                "pipeline_status": item.pipeline_status.value,
                "subject": item.subject,
                "source_layer": item.source_layer.value,
                "source_url": item.source_url,
                "item_kind": kind,
                "difficulty_est": item.difficulty_est,
                "difficulty_band": band,
                "competency": item.competency
                or (question.competency if question else None),
                "stem": stem,
                "options": options,
                "answer": answer,
                "explanation": explanation,
                "l1_id": chain.get("l1_id"),
                "l1_name": chain.get("l1_name"),
                "l2_id": chain.get("l2_id") or item.l2_id,
                "l2_name": chain.get("l2_name"),
                "l3_id": chain.get("l3_id"),
                "l3_name": chain.get("l3_name"),
                "l4_id": chain.get("l4_id") or item.l4_id,
                "l4_name": chain.get("l4_name"),
                "incomplete_tag": item.incomplete_tag,
                "quality_reviewed": item.quality_reviewed,
                "created_at": item.created_at.isoformat(),
                "collected_at": (
                    item.collected_at.isoformat() if item.collected_at else None
                ),
                "attempt_summary": summary.to_dict(),
            }
        )

    rows.sort(key=lambda r: (r["created_at"], r["content_item_id"]), reverse=True)
    total = len(rows)
    sliced = rows[max(0, offset) : max(0, offset) + max(0, limit)]

    # Facet options for cascading KP filters (from full store, not filtered rows).
    kp_options = _kp_filter_options(graph, store)

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": sliced,
        "facets": {
            "inventory_status": facet_inventory,
            "item_kind": facet_kind,
            "source_layer": facet_source,
            "difficulty_band": facet_diff,
            "l2_id": facet_l2,
            "knowledge_points": kp_options,
        },
    }


def _kp_filter_options(
    graph: KnowledgeGraph, store: ContentItemStore
) -> dict[str, list[dict[str, str]]]:
    """Distinct L1–L4 options that appear on at least one content item."""
    used_l2: set[str] = set()
    used_l4: set[str] = set()
    used_l3: set[str] = set()
    used_l1: set[str] = set()
    for item in store.all_items():
        chain = resolve_kp_chain(graph, l2_id=item.l2_id, l4_id=item.l4_id)
        for level, bucket in (
            (1, used_l1),
            (2, used_l2),
            (3, used_l3),
            (4, used_l4),
        ):
            vid = chain.get(f"l{level}_id")
            if vid:
                bucket.add(str(vid))
        if item.l2_id:
            used_l2.add(item.l2_id)
        if item.l4_id:
            used_l4.add(item.l4_id)

    def _opts(ids: set[str]) -> list[dict[str, str]]:
        out: list[dict[str, str]] = []
        for nid in sorted(ids):
            node = graph.get_node(nid)
            out.append({"id": nid, "name": node.name if node else nid})
        return out

    return {
        "l1": _opts(used_l1),
        "l2": _opts(used_l2),
        "l3": _opts(used_l3),
        "l4": _opts(used_l4),
    }


def empty_attempt_summaries() -> dict[str, AttemptSummary]:
    return {}


__all__ = [
    "INVENTORY_PENDING",
    "INVENTORY_PUBLISHED",
    "INVENTORY_REJECTED",
    "AttemptSummary",
    "build_attempt_summaries",
    "build_question_bank",
    "empty_attempt_summaries",
    "inventory_status_for",
    "resolve_kp_chain",
]
