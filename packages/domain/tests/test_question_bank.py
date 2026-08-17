"""Question bank browse/filter projection tests."""

from __future__ import annotations

from ailos_domain.content.models import PipelineStatus
from ailos_domain.content.phase1_bank import new_phase1_content_store
from ailos_domain.content.question_bank import (
    AttemptSummary,
    build_attempt_summaries,
    build_question_bank,
    inventory_status_for,
)
from ailos_domain.knowledge import load_sz_junior_math_graph


def test_phase1_bank_lists_published_with_kp_chain() -> None:
    store = new_phase1_content_store()
    graph = load_sz_junior_math_graph()
    bank = build_question_bank(store, graph, limit=50)
    assert bank["total"] >= 2
    assert bank["facets"]["inventory_status"].get("published", 0) >= 2
    published = [i for i in bank["items"] if i["inventory_status"] == "published"]
    assert published
    row = next(i for i in published if i["l4_id"] == "ALG-QUAD-L4-vieta")
    assert "一元二次方程" in row["stem"]
    assert row["source_layer"] == "official"
    assert row["item_kind"] == "multiple_choice"
    assert row["answer"] == "A"
    assert row["l2_id"] == "ALG-QUAD"
    assert row["attempt_summary"]["attempt_count"] == 0


def test_filter_by_inventory_and_l4() -> None:
    store = new_phase1_content_store()
    graph = load_sz_junior_math_graph()
    bank = build_question_bank(
        store,
        graph,
        inventory_status="published",
        l4_id="ALG-QUAD-L4-formula",
    )
    assert bank["total"] == 1
    assert bank["items"][0]["l4_id"] == "ALG-QUAD-L4-formula"


def test_attempt_summary_rollup() -> None:
    store = new_phase1_content_store()
    graph = load_sz_junior_math_graph()
    item_id = next(iter(store.all_items())).id
    summaries = build_attempt_summaries(
        [
            {
                "content_item_id": str(item_id),
                "elapsed_ms": 12000,
                "is_correct": False,
                "response": "B",
                "hint_level": 1,
            },
            {
                "content_item_id": str(item_id),
                "elapsed_ms": 8000,
                "is_correct": True,
                "response": "A",
                "hint_level": 0,
            },
        ]
    )
    bank = build_question_bank(store, graph, attempt_summaries=summaries)
    hit = next(i for i in bank["items"] if i["content_item_id"] == str(item_id))
    assert hit["attempt_summary"]["attempt_count"] == 2
    assert hit["attempt_summary"]["correct_count"] == 1
    assert hit["attempt_summary"]["last_elapsed_ms"] == 8000
    assert hit["attempt_summary"]["last_is_correct"] is True


def test_inventory_status_pending_vs_published() -> None:
    store = new_phase1_content_store()
    published = next(
        i for i in store.all_items() if i.pipeline_status is PipelineStatus.PUBLISHED
    )
    assert inventory_status_for(published) == "published"
    assert isinstance(AttemptSummary().to_dict()["attempt_count"], int)
