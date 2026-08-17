"""Quality Review QA gate — CONTENT_ENGINE §2 / QUALITY_ENGINE §4."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ailos_domain.content.errors import QualityReviewRejected
from ailos_domain.content.models import ContentItem, PipelineStatus
from ailos_domain.knowledge.grain import has_l4_descendant
from ailos_domain.knowledge.graph import KnowledgeGraph


@dataclass(frozen=True, slots=True)
class QualityReviewResult:
    passed: bool
    reviewer: str
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "reviewer": self.reviewer,
            "reasons": list(self.reasons),
        }


def review_content_item(
    item: ContentItem,
    graph: KnowledgeGraph,
    *,
    reviewer: str = "qa-rules:v1",
) -> QualityReviewResult:
    """Deterministic QA gate. Failures block Selection / publish."""
    reasons: list[str] = []

    if item.pipeline_status not in {
        PipelineStatus.DIFFICULTY_ESTIMATED,
        PipelineStatus.REVIEW_PASSED,
        PipelineStatus.REVIEW_FAILED,
    }:
        reasons.append(
            f"pipeline must reach difficulty_estimated before review; "
            f"got {item.pipeline_status.value}"
        )

    if item.parsed is None or not item.parsed.stem.strip():
        reasons.append("parsed stem required")

    if not item.fingerprint:
        reasons.append("fingerprint required")

    if not item.l2_id:
        reasons.append("l2_id required for publish (CONTENT_ENGINE §6)")
    else:
        node = graph.get_node(item.l2_id)
        if node is None:
            reasons.append(f"l2_id {item.l2_id!r} not in published graph")
        elif node.level != 2:
            reasons.append(f"l2_id {item.l2_id!r} is level={node.level}, expected 2")

    if item.l4_id:
        l4 = graph.get_node(item.l4_id)
        if l4 is None:
            reasons.append(f"l4_id {item.l4_id!r} not in published graph")
        elif l4.level != 4:
            reasons.append(f"l4_id {item.l4_id!r} is level={l4.level}, expected 4")
    else:
        if not item.incomplete_tag:
            reasons.append("missing l4_id requires explicit incomplete_tag")
        # §6 tightened 2026-08-17: L2 with published L4 descendants must tag L4;
        # incomplete_tag remains legal only for L2 without any L4 (e.g. ZKS).
        l2_node = graph.get_node(item.l2_id) if item.l2_id else None
        if (
            l2_node is not None
            and l2_node.level == 2
            and has_l4_descendant(graph, item.l2_id or "")
        ):
            reasons.append(
                f"l2_id {item.l2_id!r} has published L4 descendants; "
                "l4_id required (incomplete_tag no longer exempts)"
            )

    if not item.competency or not item.competency.strip():
        reasons.append("competency (Bloom) required")

    if not item.skill_ids:
        reasons.append("skill_ids required")

    passed = len(reasons) == 0
    return QualityReviewResult(passed=passed, reviewer=reviewer, reasons=tuple(reasons))


def assert_review_passed(result: QualityReviewResult) -> None:
    if not result.passed:
        raise QualityReviewRejected("; ".join(result.reasons))
