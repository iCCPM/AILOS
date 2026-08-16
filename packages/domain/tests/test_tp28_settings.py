"""TP-28 — model router config, planning policy, key masking."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from io import StringIO
from uuid import uuid4

from ailos_domain.ai import (
    AICapability,
    AIOrchestrator,
    AIRole,
    ConfigurableModelRouter,
    ModelRouteStore,
    StubOcrTool,
    mask_api_key,
)
from ailos_domain.events import InMemoryEventStore
from ailos_domain.fixtures import STUDENT_A_ID
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning.planning_policy import (
    DEFAULT_EXAM_PRIORITY_HOURS,
    DEFAULT_HOMEWORK_DUE_HOURS,
    PlanningPolicy,
    get_planning_policy,
    reset_planning_policy,
    set_planning_policy,
)
from ailos_domain.planning.school_priority import evaluate_school_priority
from ailos_domain.time.occupancy import DeclaredSchoolOccupancy, OccupancySource


def test_mask_api_key_shows_edges_only() -> None:
    assert mask_api_key("abcdefghijklmnop") == "abcd…mnop"
    assert mask_api_key("short") == "*****"


def test_router_uses_updated_model_id_on_next_complete() -> None:
    store = ModelRouteStore()
    router = ConfigurableModelRouter(store=store, force_stub=True)
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider="stub",
        model_id="route-before",
    )
    out1 = router.complete(
        role=AIRole.COMPANION.value,
        capability=None,
        prompt={"text": "hi"},
    )
    assert router.model_id == "route-before"
    assert isinstance(out1, dict)

    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider="stub",
        model_id="route-after-v2",
    )
    router.complete(
        role=AIRole.COMPANION.value,
        capability=None,
        prompt={"text": "hi again"},
    )
    assert router.model_id == "route-after-v2"


def test_orchestrator_audit_model_id_follows_route_without_key_leak() -> None:
    store = ModelRouteStore()
    secret = f"sk-live-SECRET-{uuid4().hex}"
    store.upsert(
        role=AIRole.COMPANION.value,
        capability=None,
        provider="stub",
        model_id="configured-companion",
        api_key=secret,
    )
    router = ConfigurableModelRouter(store=store, force_stub=True)
    store_events = InMemoryEventStore()
    orch = AIOrchestrator(
        store=store_events,
        graph=load_sz_junior_math_graph(),
        model_router=router,
        ocr=StubOcrTool(),
        twin_version_in="twin:test",
        producer_context="AI.Test",
    )
    result = orch.interact(
        student_id=STUDENT_A_ID,
        role=AIRole.COMPANION.value,
        capability=None,
        prompt={"message": "hello"},
    )
    assert result.interaction.model_id == "configured-companion"
    assert result.interaction.audit.model_id == "configured-companion"
    blob = json.dumps([e.to_record() for e in result.events], ensure_ascii=False)
    assert secret not in blob
    # Simulated log sink must also stay clean.
    log = StringIO()
    log.write(blob)
    log.write(str(result.interaction.audit.to_dict()))
    assert secret not in log.getvalue()


def test_planning_policy_change_affects_next_evaluate() -> None:
    reset_planning_policy()
    assert get_planning_policy().exam_priority_hours == DEFAULT_EXAM_PRIORITY_HOURS
    assert get_planning_policy().homework_due_hours == DEFAULT_HOMEWORK_DUE_HOURS

    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    exam = DeclaredSchoolOccupancy(
        occupancy_id="exam-1",
        source=OccupancySource.EXAM_SCHEDULE,
        start=now + timedelta(hours=60),
        end=now + timedelta(hours=62),
        label="midterm",
    )
    # Default 48h: 60h-away exam does not suppress.
    d0 = evaluate_school_priority((exam,), now=now)
    assert d0.exam_within_48h is False

    set_planning_policy(PlanningPolicy(exam_priority_hours=72, homework_due_hours=24))
    d1 = evaluate_school_priority((exam,), now=now)
    assert d1.exam_within_48h is True

    reset_planning_policy()
    d2 = evaluate_school_priority((exam,), now=now)
    assert d2.exam_within_48h is False


def test_defaults_keep_homework_24h_behavior() -> None:
    reset_planning_policy()
    now = datetime(2026, 8, 16, 12, 0, tzinfo=UTC)
    hw = DeclaredSchoolOccupancy(
        occupancy_id="hw-1",
        source=OccupancySource.HOMEWORK,
        start=now,
        end=now + timedelta(hours=12),
        label="due soon",
    )
    far = DeclaredSchoolOccupancy(
        occupancy_id="hw-2",
        source=OccupancySource.HOMEWORK,
        start=now,
        end=now + timedelta(days=3),
        label="far",
    )
    assert evaluate_school_priority((hw,), now=now).homework_due_or_imminent is True
    assert evaluate_school_priority((far,), now=now).homework_due_or_imminent is False


def test_capability_route_change() -> None:
    store = ModelRouteStore()
    router = ConfigurableModelRouter(store=store, force_stub=True)
    store.upsert(
        role=AIRole.EXAMINER.value,
        capability=AICapability.GENERATING.value,
        provider="stub",
        model_id="gen-model-x",
    )
    router.complete(
        role=AIRole.EXAMINER.value,
        capability=AICapability.GENERATING.value,
        prompt={"draft": True},
    )
    assert router.model_id == "gen-model-x"
