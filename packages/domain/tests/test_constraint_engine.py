"""TP-16: Constraint Engine — constraint-score:v1 + Drum (T-TOC1 / CONSTRAINT_MODEL §8)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from ailos_domain.constraint import (
    ALGORITHM_VERSION,
    EVENT_CONSTRAINT_RECALCULATED,
    FORGETTING_DUE_URGENCY_FLOOR,
    GOLDEN_DRUM_CONSTRAINT_ID,
    GOLDEN_FORGETTING_KP,
    OFF_CHAIN_GOAL_DEPENDENCY,
    ON_CHAIN_GOAL_DEPENDENCY,
    TIME_DRUM_ELEVATE_OPTIONS,
    BufferReduceRiskNote,
    ConstraintEngine,
    ConstraintTwinInput,
    ConstraintType,
    ElevateOption,
    assert_exam_does_not_invent_knowledge_points,
    assert_forgetting_drum_blocks_chain_new,
    assert_time_elevate_option_allowed,
    attention_drum_allows_rest,
    constraint_score,
    count_drums,
    elevate_options_for_time_drum,
    exam_constraint_may_create_knowledge_points,
    forgetting_drum_forbids_chain_new,
    goal_dependency_for,
    golden_chain,
    golden_twin_input,
    has_subject_drum,
    mark_waste_low_value,
    no_goal_twin_input,
    project_constraint_from_events,
    urgency_from_exam,
)
from ailos_domain.constraint.scoring import knowledge_impact
from ailos_domain.events.store import InMemoryEventStore
from ailos_domain.knowledge import load_sz_junior_math_graph
from ailos_domain.planning.chain import build_critical_chain
from ailos_domain.time.schedule import ScheduleItemKind

CONSTRAINT_SRC = Path(__file__).resolve().parents[1] / "src" / "ailos_domain" / "constraint"

FORBIDDEN_LLM_IMPORT_ROOTS = frozenset(
    {
        "openai",
        "anthropic",
        "langchain",
        "llama_index",
        "litellm",
        "transformers",
        "google.generativeai",
        "cohere",
    }
)


def _identify(**kwargs):
    store = InMemoryEventStore()
    engine = ConstraintEngine(store)
    graph = load_sz_junior_math_graph()
    twin = kwargs.pop("twin", golden_twin_input())
    chain = kwargs.pop("chain", None)
    result = engine.identify(twin, graph=graph, chain=chain)
    return result, store, engine


# --- §8.1 Golden Twin → fixed Drum -------------------------------------------------


def test_golden_twin_fixed_drum_and_four_factors() -> None:
    result, store, _ = _identify(chain=golden_chain())
    snap = result.snapshot
    drum = snap.drum
    assert drum is not None
    assert drum.constraint_id == GOLDEN_DRUM_CONSTRAINT_ID
    assert drum.type == ConstraintType.FORGETTING
    assert drum.target_ref == GOLDEN_FORGETTING_KP
    assert drum.algorithm_version == ALGORITHM_VERSION
    assert drum.is_drum is True
    assert count_drums(snap.instances) == 1

    # Four-factor table (constraint-score:v1) — pinned for gate report.
    assert drum.impact == pytest.approx(0.85, abs=1e-12)
    assert drum.urgency == pytest.approx(FORGETTING_DUE_URGENCY_FLOOR, abs=1e-12)
    assert drum.risk == pytest.approx(0.85, abs=1e-12)
    assert drum.goal_dependency == pytest.approx(ON_CHAIN_GOAL_DEPENDENCY, abs=1e-12)
    expected = constraint_score(0.85, FORGETTING_DUE_URGENCY_FLOOR, 0.85, 1.0)
    assert drum.score == pytest.approx(expected, abs=1e-12)

    events = store.list_for_student(snap.student_id)
    assert events[-1].event_type == EVENT_CONSTRAINT_RECALCULATED
    assert events[-1].payload["drum_constraint_id"] == GOLDEN_DRUM_CONSTRAINT_ID


def test_golden_twin_stable_across_runs() -> None:
    r1, _, _ = _identify(chain=golden_chain())
    r2, _, _ = _identify(chain=golden_chain())
    assert r1.snapshot.drum_constraint_id == r2.snapshot.drum_constraint_id
    assert r1.snapshot.drum is not None and r2.snapshot.drum is not None
    assert r1.snapshot.drum.to_dict() == r2.snapshot.drum.to_dict()


# --- §8.2 Break Drum → is_drum transfers or disappears ----------------------------


def test_break_drum_recalculate_transfers_or_clears() -> None:
    store = InMemoryEventStore()
    engine = ConstraintEngine(store)
    graph = load_sz_junior_math_graph()
    chain = golden_chain()

    first = engine.identify(golden_twin_input(), graph=graph, chain=chain)
    assert first.snapshot.drum_constraint_id == GOLDEN_DRUM_CONSTRAINT_ID

    # Break Forgetting Drum: clear due/R crisis.
    second = engine.recalculate(
        golden_twin_input(broken_drum=True),
        graph=graph,
        chain=build_critical_chain(
            graph,
            ("FUN-QUAD",),
            display_mastery=golden_twin_input(broken_drum=True).display_mastery,
        ),
    )
    assert second.snapshot.drum_constraint_id != GOLDEN_DRUM_CONSTRAINT_ID
    # Old forgetting id must not remain is_drum.
    old = next(
        (c for c in second.snapshot.instances if c.constraint_id == GOLDEN_DRUM_CONSTRAINT_ID),
        None,
    )
    assert old is None or old.is_drum is False
    assert count_drums(second.snapshot.instances) <= 1
    if second.snapshot.drum is not None:
        assert second.snapshot.drum.is_drum is True


# --- §8.3 Off-chain high gap (Dep=0.2) must not beat on-chain medium --------------


def test_off_chain_high_gap_cannot_beat_on_chain_medium() -> None:
    result, _, _ = _identify(chain=golden_chain())
    snap = result.snapshot
    chain = result.chain
    assert chain is not None

    off = next(c for c in snap.instances if c.target_ref == "STP-DATA")
    assert off.goal_dependency == pytest.approx(OFF_CHAIN_GOAL_DEPENDENCY, abs=1e-12)
    assert off.type == ConstraintType.KNOWLEDGE

    on_chain_knowledge = [
        c
        for c in snap.instances
        if c.type == ConstraintType.KNOWLEDGE and c.target_ref in chain.node_ids
    ]
    assert on_chain_knowledge
    # Medium on-chain (e.g. ALG-FAC / FUN-QUAD) must outrank off-chain high gap.
    best_on = max(on_chain_knowledge, key=lambda c: c.score)
    assert best_on.goal_dependency == pytest.approx(ON_CHAIN_GOAL_DEPENDENCY, abs=1e-12)
    assert off.score < best_on.score
    assert snap.drum is not None
    assert snap.drum.target_ref != "STP-DATA"


def test_goal_dependency_values() -> None:
    graph = load_sz_junior_math_graph()
    chain = golden_chain()
    assert goal_dependency_for("ALG-FAC", chain=chain, graph=graph) == ON_CHAIN_GOAL_DEPENDENCY
    assert goal_dependency_for("STP-DATA", chain=chain, graph=graph) == OFF_CHAIN_GOAL_DEPENDENCY
    assert (
        goal_dependency_for(GOLDEN_FORGETTING_KP, chain=chain, graph=graph)
        == ON_CHAIN_GOAL_DEPENDENCY
    )


# --- §8.4 No Goal → no subject Drum ----------------------------------------------


def test_no_goal_yields_goal_constraint_not_subject_drum() -> None:
    result, _, _ = _identify(twin=no_goal_twin_input(), chain=None)
    snap = result.snapshot
    assert snap.drum is not None
    assert snap.drum.type == ConstraintType.GOAL
    assert snap.drum.target_ref == "missing_active_goal"
    assert snap.next_action is not None
    assert snap.next_action.action == "set_goal"
    assert has_subject_drum(snap) is False
    assert all(c.type == ConstraintType.GOAL for c in snap.instances)
    # Forgetting signals present in twin must not produce subject drums.
    assert not any(c.type == ConstraintType.FORGETTING for c in snap.instances)


# --- Invariant: at most one is_drum -----------------------------------------------


def test_at_most_one_is_drum_invariant() -> None:
    result, _, _ = _identify(chain=golden_chain())
    assert count_drums(result.snapshot.instances) == 1
    # Snapshot constructor enforces the invariant.
    from ailos_domain.constraint.models import ConstraintModelError, ConstraintSnapshot

    with pytest.raises(ConstraintModelError, match="at most one"):
        ConstraintSnapshot(
            twin_version="t",
            student_id=result.snapshot.student_id,
            goal_id=result.snapshot.goal_id,
            calculated_at=result.snapshot.calculated_at,
            instances=tuple(c.with_drum(True) for c in result.snapshot.instances[:2]),
            drum_constraint_id="x",
            algorithm_version=ALGORITHM_VERSION,
            next_action=None,
        )


# --- §6 business rules ------------------------------------------------------------


def test_forgetting_drum_blocks_chain_new() -> None:
    result, _, _ = _identify(chain=golden_chain())
    drum = result.snapshot.drum
    assert forgetting_drum_forbids_chain_new(drum) is True
    with pytest.raises(Exception, match="Forgetting"):
        assert_forgetting_drum_blocks_chain_new(drum, item_kind=ScheduleItemKind.CHAIN_LEARN)
    # Recall is allowed.
    assert_forgetting_drum_blocks_chain_new(drum, item_kind=ScheduleItemKind.RECALL)


def test_time_drum_elevate_options_closed_set() -> None:
    # Synthesize a Time drum via extreme shortage.
    twin = golden_twin_input()
    twin = ConstraintTwinInput(
        student_id=twin.student_id,
        twin_version=twin.twin_version,
        as_of=twin.as_of,
        goal_id=twin.goal_id,
        goal_domain_ids=twin.goal_domain_ids,
        display_mastery=twin.display_mastery,
        exam_date=twin.exam_date,
        horizon_days=twin.horizon_days,
        forgetting=(),  # avoid Forgetting winning
        available_minutes=1.0,
        chain_demand_minutes=10_000.0,
        exam_id=twin.exam_id,
        forgetting_red_ids=frozenset(),
    )
    result, _, _ = _identify(twin=twin)
    drum = result.snapshot.drum
    assert drum is not None
    assert drum.type == ConstraintType.TIME
    opts = elevate_options_for_time_drum(drum)
    assert opts == TIME_DRUM_ELEVATE_OPTIONS
    with pytest.raises(Exception, match="reduce_buffer"):
        assert_time_elevate_option_allowed(drum, ElevateOption.REDUCE_BUFFER)
    note = BufferReduceRiskNote(reason="test", recorded_at=twin.as_of)
    assert_time_elevate_option_allowed(
        drum, ElevateOption.REDUCE_BUFFER, buffer_risk_note=note
    )


def test_exam_does_not_create_knowledge_points() -> None:
    assert exam_constraint_may_create_knowledge_points() is False
    result, _, _ = _identify(chain=golden_chain())
    exams = [c for c in result.snapshot.instances if c.type == ConstraintType.EXAM]
    graph = load_sz_junior_math_graph()
    known = {n.id for n in graph.nodes()}
    for ex in exams:
        assert_exam_does_not_invent_knowledge_points(ex, known_kp_ids=known)


def test_attention_drum_allows_rest_next_action() -> None:
    twin = golden_twin_input()
    twin = ConstraintTwinInput(
        student_id=twin.student_id,
        twin_version=twin.twin_version,
        as_of=twin.as_of,
        goal_id=twin.goal_id,
        goal_domain_ids=twin.goal_domain_ids,
        display_mastery={nid: 0.95 for nid in twin.display_mastery},
        exam_date=None,  # low urgency for knowledge
        forgetting=(),
        available_minutes=10_000.0,
        attention=twin.attention.__class__(abandon_rate=0.95, short_session_rate=0.9),
        motivation=twin.motivation,
        forgetting_red_ids=frozenset(),
        mastery_threshold=0.99,  # keep some unresolved for chain
    )
    # Need unresolved nodes for chain — keep FUN-QUAD low.
    mastery = dict(twin.display_mastery)
    mastery["FUN-QUAD"] = 0.1
    mastery["ALG-QUAD"] = 0.1
    twin = ConstraintTwinInput(
        student_id=twin.student_id,
        twin_version=twin.twin_version,
        as_of=twin.as_of,
        goal_id=twin.goal_id,
        goal_domain_ids=twin.goal_domain_ids,
        display_mastery=mastery,
        exam_date=None,
        forgetting=(),
        available_minutes=10_000.0,
        attention=twin.attention,
        motivation=twin.motivation,
        forgetting_red_ids=frozenset(),
    )
    result, _, _ = _identify(twin=twin)
    # Attention may or may not win vs Knowledge; if it does, rest is allowed.
    if result.snapshot.drum and result.snapshot.drum.type == ConstraintType.ATTENTION:
        assert attention_drum_allows_rest(result.snapshot.drum) is True
        assert result.snapshot.next_action is not None
        assert result.snapshot.next_action.action == "rest"
    else:
        # Still assert the rule function itself.
        from datetime import UTC, datetime

        from ailos_domain.constraint.models import ConstraintInstance

        fake = ConstraintInstance(
            constraint_id="cstr-attention-session_load",
            student_id=twin.student_id,
            goal_id=twin.goal_id,
            type=ConstraintType.ATTENTION,
            target_ref="session_load",
            impact=0.9,
            urgency=0.5,
            risk=0.9,
            goal_dependency=1.0,
            score=0.405,
            is_drum=True,
            calculated_at=datetime(2026, 8, 16, tzinfo=UTC),
            twin_version=twin.twin_version,
        )
        assert attention_drum_allows_rest(fake) is True


def test_waste_low_value_mark_interface() -> None:
    result, _, _ = _identify(chain=golden_chain())
    drum = result.snapshot.drum
    assert drum is not None
    mark = mark_waste_low_value(
        student_id=drum.student_id,
        drum=drum,
        node_id="STP-DATA",
        created_at=drum.calculated_at,
    )
    assert mark.type == "LowValue"
    assert mark.drum_constraint_id == drum.constraint_id
    assert "type" in mark.to_dict()


# --- AI boundary: no LLM path -----------------------------------------------------


def test_constraint_package_has_no_llm_imports() -> None:
    violations: list[str] = []
    for path in sorted(CONSTRAINT_SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if alias.name in FORBIDDEN_LLM_IMPORT_ROOTS or root in {
                        "openai",
                        "anthropic",
                        "langchain",
                        "litellm",
                    }:
                        violations.append(f"{path.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] in {
                    "openai",
                    "anthropic",
                    "langchain",
                    "litellm",
                    "transformers",
                }:
                    violations.append(f"{path.name}: from {node.module}")
    assert violations == []


def test_identify_signature_has_no_llm_parameter() -> None:
    import inspect

    sig = inspect.signature(ConstraintEngine.identify)
    params = set(sig.parameters)
    assert "llm" not in params
    assert "ai" not in params
    assert "explanation" not in params
    assert "proposal" not in params


def test_ai_explanation_cannot_change_score() -> None:
    """Architecture contract: Score is pure; explanation strings are irrelevant."""
    result, _, _ = _identify(chain=golden_chain())
    drum = result.snapshot.drum
    assert drum is not None
    score_before = drum.score
    # Caller-side "AI explanation" must not feed into engine — re-identify identical.
    result2, _, _ = _identify(chain=golden_chain())
    assert result2.snapshot.drum is not None
    assert result2.snapshot.drum.score == score_before
    # Pure function equality:
    assert constraint_score(drum.impact, drum.urgency, drum.risk, drum.goal_dependency) == (
        drum.score
    )


def test_derived_state_replay_from_event() -> None:
    result, store, _ = _identify(chain=golden_chain())
    events = store.list_for_student(result.snapshot.student_id)
    projected = project_constraint_from_events(events)
    assert projected is not None
    assert projected.drum_constraint_id == result.snapshot.drum_constraint_id
    assert projected.algorithm_version == ALGORITHM_VERSION


def test_urgency_forgetting_due_floor() -> None:
    from datetime import date

    u = urgency_from_exam(
        as_of=date(2026, 8, 16),
        exam_date=date(2026, 12, 1),
        horizon_days=90.0,
        forgetting_due=True,
    )
    assert u >= FORGETTING_DUE_URGENCY_FLOOR


def test_knowledge_impact_uses_chain_length() -> None:
    graph = load_sz_junior_math_graph()
    chain = golden_chain()
    impact = knowledge_impact(
        "ALG-FAC",
        chain=chain,
        graph=graph,
        display_mastery=golden_twin_input().display_mastery,
    )
    assert 0.0 < impact <= 1.0
