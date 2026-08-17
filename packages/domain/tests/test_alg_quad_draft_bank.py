"""ALG-QUAD draft bank — dry-run every draft through the pipeline WITHOUT publish.

草案纪律（DOMAIN_MODEL §2.4 / CONTENT_ENGINE §2）：AI 草案不得自动入库；
这里验证每条草案具备「评审后可发布」的质量（解析、打标、去重、QA 门全过），
但测试全程不调用 publish，ItemSelector 不可见。
"""

from __future__ import annotations

from collections import Counter

from ailos_domain.content import (
    ContentItemStore,
    ContentPipeline,
    PipelineStatus,
    TaggingInput,
)
from ailos_domain.content.alg_quad_draft_bank import (
    ALG_QUAD_DRAFT_ITEMS,
    ALG_QUAD_L2_ID,
    render_draft_text,
)
from ailos_domain.content.fingerprint import stem_fingerprint
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.subjects import Subject

EXPECTED_L4_COUNT = 9
EXPECTED_ITEMS_PER_L4 = 12  # 10 客观 + 2 解答骨架（CONTENT_STRATEGY §6 最小包）


def _new_pipeline() -> ContentPipeline:
    return ContentPipeline(
        store=ContentItemStore(),
        graph=load_sz_junior_math_graph(),
    )


def test_draft_counts_meet_minimal_pack() -> None:
    assert len(ALG_QUAD_DRAFT_ITEMS) == EXPECTED_L4_COUNT * EXPECTED_ITEMS_PER_L4
    by_l4 = Counter(i["l4"] for i in ALG_QUAD_DRAFT_ITEMS)
    assert len(by_l4) == EXPECTED_L4_COUNT
    for l4_id, count in by_l4.items():
        assert count == EXPECTED_ITEMS_PER_L4, l4_id
        kinds = Counter(
            i["kind"] for i in ALG_QUAD_DRAFT_ITEMS if i["l4"] == l4_id
        )
        assert kinds["mc"] >= 10, l4_id
        assert kinds["open"] >= 2, l4_id


def test_draft_stems_have_unique_fingerprints() -> None:
    fps = [stem_fingerprint(i["stem"]) for i in ALG_QUAD_DRAFT_ITEMS]
    assert len(set(fps)) == len(fps)


def test_every_draft_survives_pipeline_to_review_without_publish() -> None:
    pipe = _new_pipeline()
    for draft in ALG_QUAD_DRAFT_ITEMS:
        item = pipe.park_ai_draft(
            content_body=render_draft_text(draft),
            subject=Subject.MATHEMATICS.value,
            knowledge_point_ids=[draft["l4"]],
            competency=draft["competency"],
        )
        assert item.pipeline_status == PipelineStatus.PENDING_CONTENT_PIPELINE
        pipe.accept_parked_draft(item.id)
        pipe.run_ocr(item.id)
        pipe.run_parsing(item.id)
        pipe.run_normalization(item.id)
        pipe.run_tagging(
            item.id,
            TaggingInput(
                l2_id=ALG_QUAD_L2_ID,
                l4_id=draft["l4"],
                incomplete_tag=False,
                competency=draft["competency"],
                skill_ids=(f"bloom-{draft['competency']}",),
            ),
        )
        item = pipe.run_deduplication(item.id)
        assert item.pipeline_status == PipelineStatus.DEDUPED, draft["stem"]
        pipe.run_difficulty_estimation(item.id)
        item = pipe.run_quality_review(item.id)
        assert item.pipeline_status == PipelineStatus.REVIEW_PASSED, (
            draft["stem"],
            item.parsed,
        )
        # Parsed shape sanity: mc keeps 4 options + answer; open keeps accepted.
        assert item.parsed is not None
        if draft["kind"] == "mc":
            assert item.parsed.spec["kind"] == "multiple_choice"
            assert set(item.parsed.spec["options"]) == {"A", "B", "C", "D"}
            assert item.parsed.spec.get("answer") == draft["answer"]
        else:
            assert item.parsed.spec["kind"] == "open"
            assert item.parsed.spec["accepted"]
    # 草案纪律：干跑全程零发布，选题器看不到任何题。
    assert pipe.store.questions_published() == ()
