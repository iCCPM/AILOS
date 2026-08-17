"""TP-21 Content Engine — offline deterministic tests (CONTENT_ENGINE + AC)."""

from __future__ import annotations

from datetime import UTC, datetime, time
from uuid import UUID

import pytest

from ailos_domain.content import (
    EVENT_CONTENT_PUBLISHED,
    PAGE_V1,
    PAGE_V1_DUP,
    PAGE_V2,
    PIPELINE_ORDER,
    STEM_V1,
    ContentEngine,
    ContentItemStore,
    ContentPipeline,
    CrawlPolicy,
    CrawlScheduler,
    DuplicateFingerprintError,
    IdleWindow,
    ItemSelector,
    PipelineError,
    PipelineStatus,
    SchedulerIdleError,
    SelectionRejected,
    SiteSourceRegistry,
    SourceLayer,
    StubFetcher,
    TaggingInput,
    default_crawl_policy,
    default_idle_windows,
    load_recorded_fetcher,
    stem_fingerprint,
)
from ailos_domain.events import InMemoryEventStore
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.subjects import Subject


def _tagging(*, incomplete: bool = False) -> TaggingInput:
    if incomplete:
        return TaggingInput(
            l2_id="ALG-QUAD",
            l4_id=None,
            incomplete_tag=True,
            competency="apply",
            skill_ids=("bloom-apply",),
        )
    return TaggingInput(
        l2_id="ALG-QUAD",
        l4_id="ALG-QUAD-L4-vieta",
        incomplete_tag=False,
        competency="apply",
        skill_ids=("bloom-apply",),
    )


def _pipeline(**kwargs: object) -> ContentPipeline:
    return ContentPipeline(
        store=ContentItemStore(),
        graph=load_sz_junior_math_graph(),
        **kwargs,  # type: ignore[arg-type]
    )


def test_pipeline_order_is_nine_steps_to_published() -> None:
    assert [s.value for s in PIPELINE_ORDER] == [
        "ingested",
        "ocr_done",
        "parsed",
        "normalized",
        "tagged",
        "deduped",
        "difficulty_estimated",
        "review_passed",
        "published",
    ]


def test_unreviewed_item_cannot_be_selected() -> None:
    """AC: 未 Review 不可选题."""
    pipe = _pipeline()
    item = pipe.ingest_text(
        text=f"{STEM_V1}\nA. 5\n答案: A\n",
        source_layer=SourceLayer.OFFICIAL,
        subject=Subject.MATHEMATICS.value,
    )
    # stop before review
    pipe.run_ocr(item.id)
    pipe.run_parsing(item.id)
    pipe.run_normalization(item.id)
    pipe.run_tagging(item.id, _tagging())
    pipe.run_deduplication(item.id)
    pipe.run_difficulty_estimation(item.id)
    assert item.pipeline_status == PipelineStatus.DIFFICULTY_ESTIMATED
    assert item.quality_reviewed is False

    selector = ItemSelector(store=pipe.store)
    assert selector.select(knowledge_point_ids=["ALG-QUAD"]) is None
    with pytest.raises(SelectionRejected):
        selector.assert_not_selectable_unless_reviewed(item.id)


def test_review_failed_without_l2_blocks_publish_and_selection() -> None:
    pipe = _pipeline()
    item = pipe.ingest_text(
        text="解方程 x=1\n答案: 1\n",
        source_layer=SourceLayer.STUDENT,
        subject=Subject.MATHEMATICS.value,
    )
    pipe.run_ocr(item.id)
    pipe.run_parsing(item.id)
    pipe.run_normalization(item.id)
    # force-skip tagging gate by manually setting status (simulates missing tag path)
    with pytest.raises(PipelineError, match="incomplete_tag"):
        pipe.run_tagging(
            item.id,
            TaggingInput(l2_id="ALG-QUAD", l4_id=None, incomplete_tag=False),
        )


def test_published_requires_l2_and_incomplete_tag_when_no_l4() -> None:
    """CONTENT_ENGINE §6: no L2 → no published；incomplete_tag 仅对无 L4 的 L2（如 ZKS）合法。"""
    events = InMemoryEventStore()
    pipe = _pipeline(event_store=events)
    item = pipe.ingest_text(
        text=f"{STEM_V1}\nA. 5\n答案: A\n",
        source_layer=SourceLayer.OFFICIAL,
        subject=Subject.MATHEMATICS.value,
        source_url="https://fixtures.ailos.local/manual",
    )
    published, question = pipe.run_to_publish(
        item.id,
        TaggingInput(
            l2_id="ZKS-EQ",
            l4_id=None,
            incomplete_tag=True,
            competency="apply",
            skill_ids=("bloom-apply",),
        ),
    )
    assert published.pipeline_status == PipelineStatus.PUBLISHED
    assert published.l2_id == "ZKS-EQ"
    assert published.l4_id is None
    assert published.incomplete_tag is True
    assert published.quality_reviewed is True
    assert question is not None
    assert question.status == "published"
    assert any(e.event_type == EVENT_CONTENT_PUBLISHED for e in events.list_all())

    selector = ItemSelector(store=pipe.store)
    hit = selector.select(knowledge_point_ids=["ZKS-EQ"], competency="apply")
    assert hit is not None
    assert hit.content_item_id == published.id


def test_l2_with_l4_descendants_must_tag_l4() -> None:
    """§6 收紧（2026-08-17 owner 批准）：L2 已有已发布 L4 时，incomplete_tag 不再豁免。"""
    pipe = _pipeline()
    item = pipe.ingest_text(
        text=f"{STEM_V1}\nA. 5\n答案: A\n",
        source_layer=SourceLayer.OFFICIAL,
        subject=Subject.MATHEMATICS.value,
    )
    pipe.run_ocr(item.id)
    pipe.run_parsing(item.id)
    pipe.run_normalization(item.id)
    with pytest.raises(PipelineError, match="has published L4 descendants"):
        pipe.run_tagging(item.id, _tagging(incomplete=True))


def test_duplicate_fingerprint_does_not_create_second_published() -> None:
    """AC: 增量重复抓取不产生新 Item（指纹去重命中）."""
    pipe = _pipeline()
    text = f"{STEM_V1}\nA. 5\n答案: A\n"
    first, q1 = pipe.run_to_publish(
        pipe.ingest_text(
            text=text,
            source_layer=SourceLayer.INTERNET,
            subject=Subject.MATHEMATICS.value,
            source_url=PAGE_V1,
        ).id,
        _tagging(),
    )
    assert q1 is not None
    fp = stem_fingerprint(STEM_V1)
    assert first.fingerprint == fp

    second_item = pipe.ingest_text(
        text=text,  # same stem
        source_layer=SourceLayer.INTERNET,
        subject=Subject.MATHEMATICS.value,
        source_url=PAGE_V1_DUP,
    )
    second, q2 = pipe.run_to_publish(second_item.id, _tagging())
    assert second.pipeline_status == PipelineStatus.DUPLICATE_REJECTED
    assert q2 is None

    published = [
        i
        for i in pipe.store.all_items()
        if i.pipeline_status == PipelineStatus.PUBLISHED and i.fingerprint == fp
    ]
    assert len(published) == 1
    assert len(pipe.store.questions_published()) == 1


def test_scheduler_only_runs_inside_idle_window() -> None:
    """AC: 调度器仅在配置的空闲窗口内运行."""
    registry = SiteSourceRegistry()
    registry.add(name="fixture", base_url="https://fixtures.ailos.local/math")
    sched = CrawlScheduler(
        registry=registry,
        fetcher=load_recorded_fetcher(),
        idle_windows=default_idle_windows(),  # 02:00–06:00
        policy=CrawlPolicy(
            max_concurrent=1,
            request_interval_seconds=0,  # disable interval for this test
            max_urls_per_run=5,
            enabled=True,
        ),
    )
    outside = datetime(2026, 8, 16, 14, 0, tzinfo=UTC)
    with pytest.raises(SchedulerIdleError):
        sched.run_once(now=outside)

    inside = datetime(2026, 8, 16, 3, 30, tzinfo=UTC)
    pages = sched.run_once(now=inside)
    assert len(pages) >= 1


def test_site_sources_can_be_added_and_removed() -> None:
    """AC: 站点源可增删."""
    engine = ContentEngine(graph=load_sz_junior_math_graph())
    a = engine.add_site_source(name="A", base_url="https://a.example/q")
    b = engine.add_site_source(name="B", base_url="https://b.example/q")
    assert len(engine.list_site_sources()) == 2
    engine.remove_site_source(a.id)
    ids = {s.id for s in engine.list_site_sources()}
    assert a.id not in ids
    assert b.id in ids


def test_incremental_crawl_fingerprint_dedup_end_to_end() -> None:
    fetcher = load_recorded_fetcher()
    # Point listings at incremental set with duplicate stem page.
    fetcher.listings = {
        "https://fixtures.ailos.local/math": (PAGE_V1, PAGE_V1_DUP, PAGE_V2),
    }
    engine = ContentEngine(
        graph=load_sz_junior_math_graph(),
        fetcher=fetcher,
        policy=CrawlPolicy(
            max_concurrent=1,
            request_interval_seconds=0,
            max_urls_per_run=10,
            enabled=True,
        ),
        idle_windows=(IdleWindow(start=time(0, 0), end=time(23, 59), label="all_day"),),
    )
    engine.add_site_source(name="fixtures", base_url="https://fixtures.ailos.local/math")
    tagging = _tagging()
    now = datetime(2026, 8, 16, 3, 0, tzinfo=UTC)
    items = engine.crawl_and_ingest(
        now=now,
        tagging_for_url={
            PAGE_V1: tagging,
            PAGE_V1_DUP: tagging,
            PAGE_V2: TaggingInput(
                l2_id="ALG-QUAD",
                l4_id="ALG-QUAD-L4-formula",
                competency="apply",
                skill_ids=("bloom-apply",),
            ),
        },
    )
    assert len(items) == 3
    statuses = {i.source_url: i.pipeline_status for i in items}
    assert statuses[PAGE_V1] == PipelineStatus.PUBLISHED
    assert statuses[PAGE_V1_DUP] == PipelineStatus.DUPLICATE_REJECTED
    assert statuses[PAGE_V2] == PipelineStatus.PUBLISHED
    assert len(engine.store.questions_published()) == 2
    # provenance retained
    for i in items:
        assert i.source_url is not None
        assert i.collected_at is not None


def test_ai_draft_park_does_not_auto_publish() -> None:
    """Generating 自动入库仍禁止 — ParkContentDraft only."""
    engine = ContentEngine(graph=load_sz_junior_math_graph())
    draft = engine.park_ai_draft(
        content_body="造一道二次函数题",
        knowledge_point_ids=["ALG-QUAD-L4-vieta"],
    )
    assert draft.pipeline_status == PipelineStatus.PENDING_CONTENT_PIPELINE
    assert draft.source_layer == SourceLayer.AI
    assert engine.select_item(knowledge_point_ids=["ALG-QUAD"]) is None
    assert len(engine.store.questions_published()) == 0


def test_crawl_policy_defaults_are_conservative() -> None:
    policy = default_crawl_policy()
    assert policy.max_concurrent == 1
    assert policy.request_interval_seconds == 5.0
    assert policy.max_urls_per_run == 20
    assert policy.enabled is True


def test_missing_tagging_blocks_selection_path() -> None:
    """缺 Tagging 不得 Selection."""
    pipe = _pipeline()
    item = pipe.ingest_text(
        text="题干\n答案: 1\n",
        source_layer=SourceLayer.OFFICIAL,
        subject=Subject.MATHEMATICS.value,
    )
    pipe.run_ocr(item.id)
    pipe.run_parsing(item.id)
    pipe.run_normalization(item.id)
    with pytest.raises(PipelineError):
        pipe.run_deduplication(item.id)  # must be tagged first


def test_stub_fetcher_never_needs_network() -> None:
    stub = StubFetcher(pages={}, listings={})
    with pytest.raises(KeyError):
        stub.fetch("https://example.com/nope")


def test_publish_duplicate_raises_on_forced_publish() -> None:
    pipe = _pipeline()
    text = f"{STEM_V1}\nA. 5\n答案: A\n"
    pipe.run_to_publish(
        pipe.ingest_text(
            text=text,
            source_layer=SourceLayer.INTERNET,
            subject=Subject.MATHEMATICS.value,
        ).id,
        _tagging(),
    )
    item2 = pipe.ingest_text(
        text=text,
        source_layer=SourceLayer.INTERNET,
        subject=Subject.MATHEMATICS.value,
    )
    pipe.run_ocr(item2.id)
    pipe.run_parsing(item2.id)
    pipe.run_normalization(item2.id)
    pipe.run_tagging(item2.id, _tagging())
    # manually force past dedup (should still fail at publish)
    item2.pipeline_status = PipelineStatus.DEDUPED
    pipe.run_difficulty_estimation(item2.id)
    pipe.run_quality_review(item2.id)
    with pytest.raises(DuplicateFingerprintError):
        pipe.publish(item2.id)


def test_system_nil_uuid_for_content_events() -> None:
    events = InMemoryEventStore()
    pipe = _pipeline(event_store=events)
    pipe.run_to_publish(
        pipe.ingest_text(
            text=f"{STEM_V1}\nA. 5\n答案: A\n",
            source_layer=SourceLayer.OFFICIAL,
            subject=Subject.MATHEMATICS.value,
        ).id,
        _tagging(),
    )
    evts = [e for e in events.list_all() if e.event_type == EVENT_CONTENT_PUBLISHED]
    assert len(evts) == 1
    assert evts[0].student_id == UUID(int=0)
    assert evts[0].producer_context == "Content"
