"""TP-42: explicit publish of alg_chain_draft_bank through current QA + Selector."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from ailos_domain.content.alg_chain_draft_bank import (
    ALG_CHAIN_DRAFT_ITEMS,
    L4_TO_L2,
    _draft_fingerprint,
    publish_alg_chain_draft_bank,
)
from ailos_domain.content.models import (
    ContentItem,
    ContentItemStore,
    ParsedPayload,
    PipelineStatus,
    SourceLayer,
)
from ailos_domain.content.pipeline import ContentPipeline
from ailos_domain.content.publish_p1_pack import (
    K_L4_IDS,
    MIN_OBJECTIVE_PER_L4,
    MIN_SKELETON_PER_L4,
    coverage_matrix,
    publish_p1_alg_chain_pack,
    render_coverage_markdown,
    selector_sample_report,
    unpublished_must_be_invisible,
)
from ailos_domain.content.selector import ItemSelector
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.subjects import Subject

REPO = Path(__file__).resolve().parents[3]


def _pipeline() -> ContentPipeline:
    return ContentPipeline(store=ContentItemStore(), graph=load_sz_junior_math_graph())


def test_qa_gate_still_requires_l4() -> None:
    text = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "ailos_domain"
        / "content"
        / "qa.py"
    ).read_text(encoding="utf-8")
    assert "l4_id required" in text
    assert "competency (Bloom) required" in text
    assert set(K_L4_IDS) == set(L4_TO_L2)
    assert len(K_L4_IDS) == 33


def test_explicit_publish_meets_min_coverage_and_qa_fields() -> None:
    pipe = _pipeline()
    stats = publish_p1_alg_chain_pack(pipe)
    assert stats["published"] == len(ALG_CHAIN_DRAFT_ITEMS)
    matrix = coverage_matrix(pipe.store)
    assert matrix["all_meet_min"] is True
    for row in matrix["per_l4"]:
        assert row["objective"] >= MIN_OBJECTIVE_PER_L4, row
        assert row["skeleton"] >= MIN_SKELETON_PER_L4, row
    sampling = selector_sample_report(pipe.store)
    assert sampling["ok"] is True
    graph = load_sz_junior_math_graph()
    by_fp = {_draft_fingerprint(d): d for d in ALG_CHAIN_DRAFT_ITEMS}
    fps: list[str] = []
    for q in pipe.store.questions_published():
        item = pipe.store.require(q.content_item_id)
        assert item.pipeline_status is PipelineStatus.PUBLISHED
        assert item.quality_reviewed is True
        assert item.l4_id in K_L4_IDS
        node = graph.get_node(item.l4_id or "")
        assert node is not None and int(node.level) == 4
        assert item.competency
        assert item.fingerprint
        fps.append(item.fingerprint)
        spec = dict(q.spec or {})
        kind = str(spec.get("kind") or "")
        draft = by_fp[item.fingerprint]
        if kind in {"mc", "multiple_choice"}:
            assert spec.get("answer") == draft["answer"]
        assert item.difficulty_est is not None
        assert item.source_layer is SourceLayer.AI
    assert len(fps) == len(set(fps))
    assert unpublished_must_be_invisible(pipe.store) is True


def test_ingested_and_rejected_never_selectable() -> None:
    pipe = _pipeline()
    publish_p1_alg_chain_pack(pipe)
    ghost = ContentItem(
        id=uuid4(),
        source_layer=SourceLayer.AI,
        subject=Subject.MATHEMATICS.value,
        pipeline_status=PipelineStatus.INGESTED,
        fingerprint="ghost-not-published",
        created_at=datetime(2026, 8, 18, tzinfo=UTC),
        parsed=ParsedPayload(
            stem="ghost stem that must not be selected",
            spec={"kind": "multiple_choice", "answer": "A"},
        ),
        l2_id="ALG-RAT",
        l4_id="ALG-RAT-L4-concept",
        quality_reviewed=False,
    )
    pipe.store.add(ghost)
    selector = ItemSelector(pipe.store)
    q = selector.select(knowledge_point_ids=["ALG-RAT-L4-concept"])
    assert q is not None
    assert q.content_item_id != ghost.id
    assert ghost.id not in {x.content_item_id for x in pipe.store.questions_published()}


def test_startup_modules_do_not_auto_publish_chain_pack() -> None:
    api_src = REPO / "apps" / "api" / "src" / "ailos_api"
    for name in ("bootstrap.py", "http_app.py", "content_runtime.py"):
        text = (api_src / name).read_text(encoding="utf-8")
        assert "publish_alg_chain_draft_bank" not in text, name
        assert "publish_p1_alg_chain_pack" not in text, name


def test_cli_one_shot_publish_and_report() -> None:
    env = os.environ.copy()
    src = str(REPO / "packages" / "domain" / "src")
    env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(
        [sys.executable, "-m", "ailos_domain.content.publish_p1_pack"],
        cwd=str(REPO / "packages" / "domain"),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "ALG-RAT-L4-concept" in proc.stdout
    assert "抽样通过：是" in proc.stdout
    payload = proc.stdout.split("\n#")[0]
    data = json.loads(payload)
    assert data["coverage"]["all_meet_min"] is True
    assert data["selector"]["ok"] is True


def test_markdown_matrix_lists_every_k_node() -> None:
    pipe = _pipeline()
    publish_alg_chain_draft_bank(pipe)
    md = render_coverage_markdown(
        coverage_matrix(pipe.store), selector_sample_report(pipe.store)
    )
    for l4 in K_L4_IDS:
        assert f"`{l4}`" in md
    assert str(MIN_OBJECTIVE_PER_L4) in md
    assert str(MIN_SKELETON_PER_L4) in md
