"""TP-42 — explicit one-shot publish of the P1 ALG-chain published pack.

Never imported by API startup / bootstrap / ContentEngine construction.
Operator:

    python -m ailos_domain.content.publish_p1_pack

Then inspect coverage + Item Selector sampling on stdout.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ailos_domain.content.alg_chain_draft_bank import (
    L4_TO_L2,
    publish_alg_chain_draft_bank,
)
from ailos_domain.content.models import (
    ContentItem,
    ContentItemStore,
    ParsedPayload,
    PipelineStatus,
    QuestionProjection,
    SourceLayer,
)
from ailos_domain.content.pipeline import ContentPipeline
from ailos_domain.content.selector import ItemSelector
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.subjects import Subject

K_L4_IDS: tuple[str, ...] = tuple(sorted(L4_TO_L2))
MIN_OBJECTIVE_PER_L4 = 6
MIN_SKELETON_PER_L4 = 2
OBJECTIVE_KINDS = frozenset({"mc", "multiple_choice", "fill", "fill_blank"})
SKELETON_KINDS = frozenset({"open"})


def _database_url() -> str | None:
    raw = os.environ.get("AILOS_DATABASE_URL", "").strip()
    return raw or None


def _postgres_event_store():
    dsn = _database_url()
    if not dsn:
        return None
    from ailos_domain.events import PostgresEventStore

    return PostgresEventStore(dsn)


def published_fingerprints_from_postgres() -> frozenset[str]:
    """Idempotency set from content_item projection (empty if no DSN)."""
    dsn = _database_url()
    if not dsn:
        return frozenset()
    try:
        import psycopg

        with psycopg.connect(dsn) as conn:
            rows = conn.execute(
                "SELECT fingerprint FROM content_item WHERE pipeline_status = 'published'"
            ).fetchall()
    except Exception:
        return frozenset()
    return frozenset(str(r[0]) for r in rows if r and r[0])


def _as_uuid(value: object) -> UUID:
    return value if isinstance(value, UUID) else UUID(str(value))


def _as_dt(value: object) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    text = str(value).replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def hydrate_store_from_postgres(store: ContentItemStore) -> int:
    """Load published projections into *store* (process-level idempotent reports)."""
    dsn = _database_url()
    if not dsn:
        return 0
    try:
        import psycopg

        with psycopg.connect(dsn) as conn:
            rows = conn.execute(
                """
                SELECT
                    c.id, c.source_layer, c.source_url, c.collected_at,
                    c.fingerprint, c.l2_id, c.l4_id, c.incomplete_tag,
                    c.subject, c.difficulty_est, c.quality_reviewer, c.created_at,
                    q.id, q.stem, q.spec, q.competency,
                    q.knowledge_point_ids, q.skill_ids
                FROM content_item c
                JOIN question q ON q.content_item_id = c.id
                WHERE c.pipeline_status = 'published'
                  AND q.status = 'published'
                """
            ).fetchall()
    except Exception:
        return 0
    added = 0
    for row in rows:
        item_id = _as_uuid(row[0])
        if store.get(item_id) is not None:
            continue
        spec: dict[str, Any] = dict(row[14] or {})
        explanation = (
            str(spec["explanation"]) if spec.get("explanation") is not None else None
        )
        answer = str(spec["answer"]) if spec.get("answer") is not None else None
        stem = str(row[13] or "")
        item = ContentItem(
            id=item_id,
            source_layer=SourceLayer(str(row[1] or "ai")),
            source_url=row[2],
            collected_at=_as_dt(row[3]) if row[3] else None,
            pipeline_status=PipelineStatus.PUBLISHED,
            fingerprint=str(row[4]),
            l2_id=row[5],
            l4_id=row[6],
            incomplete_tag=bool(row[7]),
            subject=str(row[8]),
            difficulty_est=float(row[9]) if row[9] is not None else None,
            quality_reviewer=row[10],
            quality_reviewed=True,
            created_at=_as_dt(row[11]),
            competency=str(row[15] or "apply"),
            skill_ids=tuple(str(s) for s in (row[17] or ())),
            parsed=ParsedPayload(
                stem=stem,
                spec=spec,
                answer=answer,
                explanation=explanation,
            ),
        )
        question = QuestionProjection(
            id=_as_uuid(row[12]),
            content_item_id=item_id,
            stem=stem,
            spec=spec,
            competency=str(row[15] or "apply"),
            knowledge_point_ids=tuple(str(k) for k in (row[16] or ())),
            skill_ids=tuple(str(s) for s in (row[17] or ())),
            status="published",
        )
        store.register_published(item, question)
        added += 1
    return added


def new_pipeline() -> ContentPipeline:
    return ContentPipeline(
        store=ContentItemStore(),
        graph=load_sz_junior_math_graph(),
        event_store=_postgres_event_store(),
    )


def publish_p1_alg_chain_pack(pipeline: ContentPipeline) -> dict[str, int]:
    """Explicit publish entry — QA gate unchanged (run_to_publish)."""
    skip = published_fingerprints_from_postgres()
    for q in pipeline.store.questions_published():
        item = pipeline.store.get(q.content_item_id)
        if item is not None:
            skip = skip | {item.fingerprint}
    return publish_alg_chain_draft_bank(pipeline, skip_fingerprints=skip)


def _kind_of(spec: dict[str, Any] | None) -> str:
    if not spec:
        return ""
    return str(spec.get("kind") or "")


def coverage_matrix(store: ContentItemStore) -> dict[str, Any]:
    """Published coverage for K = alg_chain_draft_bank L4 manifest."""
    by_l4: dict[str, Counter[str]] = {l4: Counter() for l4 in K_L4_IDS}
    rows: list[dict[str, Any]] = []
    fps: set[str] = set()
    for q in store.questions_published():
        item = store.require(q.content_item_id)
        l4 = item.l4_id or ""
        if l4 not in by_l4:
            continue
        kind = _kind_of(dict(q.spec or {}))
        if kind in OBJECTIVE_KINDS:
            by_l4[l4]["objective"] += 1
        elif kind in SKELETON_KINDS:
            by_l4[l4]["skeleton"] += 1
        fps.add(item.fingerprint)
        rows.append(
            {
                "l4_id": l4,
                "l2_id": item.l2_id,
                "question_id": str(q.id),
                "kind": kind,
                "competency": q.competency,
                "fingerprint": item.fingerprint,
                "difficulty_est": item.difficulty_est,
                "source_layer": item.source_layer.value,
                "source_url": item.source_url,
                "has_explanation": bool(item.parsed and item.parsed.explanation),
                "subject": item.subject,
            }
        )
    per_l4 = []
    for l4 in K_L4_IDS:
        obj = int(by_l4[l4]["objective"])
        skel = int(by_l4[l4]["skeleton"])
        per_l4.append(
            {
                "l4_id": l4,
                "l2_id": L4_TO_L2[l4],
                "objective": obj,
                "skeleton": skel,
                "meets_min": obj >= MIN_OBJECTIVE_PER_L4 and skel >= MIN_SKELETON_PER_L4,
            }
        )
    return {
        "k": list(K_L4_IDS),
        "min_objective": MIN_OBJECTIVE_PER_L4,
        "min_skeleton": MIN_SKELETON_PER_L4,
        "unique_fingerprints": len(fps),
        "per_l4": per_l4,
        "items": rows,
        "all_meet_min": all(r["meets_min"] for r in per_l4),
    }


def selector_sample_report(store: ContentItemStore) -> dict[str, Any]:
    """Sample ItemSelector across every K L4 — no empty node, no duplicate-as-variant."""
    selector = ItemSelector(store)
    enabled = {Subject.MATHEMATICS.value}
    samples: list[dict[str, Any]] = []
    empty: list[str] = []
    unenabled: list[str] = []
    dupes: list[str] = []
    for l4 in K_L4_IDS:
        seen_fp: list[str] = []
        excluded: list[UUID] = []
        picked = 0
        while True:
            q = selector.select(knowledge_point_ids=[l4], exclude_question_ids=excluded)
            if q is None:
                break
            item = store.require(q.content_item_id)
            if item.subject not in enabled:
                unenabled.append(l4)
            if item.fingerprint in seen_fp:
                dupes.append(l4)
            seen_fp.append(item.fingerprint)
            excluded.append(q.id)
            picked += 1
            if picked >= MIN_OBJECTIVE_PER_L4 + MIN_SKELETON_PER_L4:
                break
        if picked == 0:
            empty.append(l4)
        samples.append(
            {
                "l4_id": l4,
                "sampled": picked,
                "fingerprints": seen_fp,
                "empty": picked == 0,
            }
        )
    return {
        "samples": samples,
        "empty_nodes": empty,
        "unenabled_subject_nodes": unenabled,
        "duplicate_as_variant": dupes,
        "ok": not empty and not unenabled and not dupes,
    }


def render_coverage_markdown(matrix: dict[str, Any], sampling: dict[str, Any]) -> str:
    lines = [
        "# P1 关键链 published 覆盖矩阵（TP-42）",
        "",
        "权威范围 K = `alg_chain_draft_bank` manifest 中的 L4。"
        "发布入口必须显式执行 `python -m ailos_domain.content.publish_p1_pack`，"
        "禁止应用启动自动发布。",
        "",
        f"最低门槛：每 L4 ≥{matrix['min_objective']} 客观题 + ≥{matrix['min_skeleton']} 解答骨架。",
        f"全部达标：{'是' if matrix['all_meet_min'] else '否'}。"
        f" 唯一指纹数：{matrix['unique_fingerprints']}。",
        "",
        "| L4 | L2 | 客观题 | 解答骨架 | 达标 |",
        "|---|---|---:|---:|---|",
    ]
    for row in matrix["per_l4"]:
        flag = "yes" if row["meets_min"] else "NO"
        lines.append(
            "| `{l4}` | `{l2}` | {obj} | {sk} | {flag} |".format(
                l4=row["l4_id"],
                l2=row["l2_id"],
                obj=row["objective"],
                sk=row["skeleton"],
                flag=flag,
            )
        )
    lines.extend(
        [
            "",
            "## Item Selector 抽样",
            "",
            f"- 空节点：{sampling['empty_nodes'] or '无'}",
            f"- 未启用学科：{sampling['unenabled_subject_nodes'] or '无'}",
            f"- 重复题冒充变式：{sampling['duplicate_as_variant'] or '无'}",
            f"- 抽样通过：{'是' if sampling['ok'] else '否'}",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def unpublished_must_be_invisible(store: ContentItemStore) -> bool:
    """draft/ingested/rejected never selectable."""
    selector = ItemSelector(store)
    for item in store.all_items():
        if item.pipeline_status != PipelineStatus.PUBLISHED:
            q = selector.select(
                knowledge_point_ids=[item.l4_id or item.l2_id or ""],
            )
            if q is not None and q.content_item_id == item.id:
                return False
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Explicit TP-42 publish of alg_chain_draft_bank (never auto at startup)."
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Do not publish; report coverage from PG hydrate when DSN is set.",
    )
    args = parser.parse_args(argv)
    pipeline = new_pipeline()
    stats: dict[str, int] = {"published": 0, "skipped_existing": 0}
    if not args.report_only:
        stats = publish_p1_alg_chain_pack(pipeline)
    # Process-level idempotency: coverage/selector always from PG projections when DSN set.
    if _database_url():
        hydrate_store_from_postgres(pipeline.store)
    matrix = coverage_matrix(pipeline.store)
    sampling = selector_sample_report(pipeline.store)
    print(
        json.dumps(
            {
                "publish_stats": stats,
                "coverage": {
                    "k": len(matrix["k"]),
                    "all_meet_min": matrix["all_meet_min"],
                    "unique_fingerprints": matrix["unique_fingerprints"],
                    "per_l4": matrix["per_l4"],
                },
                "selector": {
                    "ok": sampling["ok"],
                    "empty_nodes": sampling["empty_nodes"],
                    "unenabled_subject_nodes": sampling["unenabled_subject_nodes"],
                    "duplicate_as_variant": sampling["duplicate_as_variant"],
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print(render_coverage_markdown(matrix, sampling))
    if not args.report_only and (not matrix["all_meet_min"] or not sampling["ok"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
