"""TP-06: application Command/Query boundary (T-W1) — no business writes."""

from __future__ import annotations

import pytest

from ailos_api.application import (
    CommandRejected,
    dispatch_command,
    get_query_gateway,
)


def test_query_gateway_returns_contract_shaped_knowledge_map() -> None:
    gw = get_query_gateway()
    payload = gw.knowledge_map_partial()
    assert "knowledge_points" in payload
    assert "skills" in payload
    assert "mastery_competencies" in payload
    assert gw.student_profile_a()["enabled_subjects"] == ["Mathematics"]


def test_dispatch_rejects_unknown_command_type() -> None:
    with pytest.raises(CommandRejected, match="unknown command_type"):
        dispatch_command(
            {
                "command_type": "WriteMasteryDirectly",
                "student_id": "11111111-1111-4111-8111-111111111111",
            }
        )


def test_dispatch_rejects_missing_fields() -> None:
    with pytest.raises(CommandRejected, match="missing fields"):
        dispatch_command({"command_type": "OpenMistake", "student_id": "x"})


def test_known_deferred_commands_stop_at_boundary_without_domain_write() -> None:
    """OpenMistake handled by TP-22; StartNextAction handled by TP-20."""
    from ailos_api.mistake_runtime import reset_mistake_runtime

    reset_mistake_runtime()
    result = dispatch_command(
        {
            "command_type": "OpenMistake",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "mistake_id": "22222222-2222-4222-8222-222222222201",
        }
    )
    assert result.status == "ok"
    assert result.payload is not None
    assert result.payload["opened"] is True
    assert result.payload["mastery_touched"] is False
    assert result.payload["mistake"]["id"] == (
        "22222222-2222-4222-8222-222222222201"
    )


def test_start_next_action_handled_by_tp20() -> None:
    from ailos_api.event_store import reset_event_store
    from ailos_api.twin_runtime import reset_twin_runtime

    reset_event_store()
    reset_twin_runtime()
    created = dispatch_command(
        {
            "command_type": "CreateAndActivateGoal",
            "student_id": "11111111-1111-4111-8111-111111111111",
        }
    )
    assert created.status == "ok"
    result = dispatch_command(
        {
            "command_type": "StartNextAction",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "plan_item_id": None,
        }
    )
    assert result.status == "ok"
    assert result.payload is not None
    assert result.payload["started"] is True
    assert result.payload["mastery_touched"] is False


def test_send_companion_message_handled_by_tp19() -> None:
    from ailos_api.tutor_runtime import reset_tutor_runtime

    reset_tutor_runtime()
    result = dispatch_command(
        {
            "command_type": "SendCompanionMessage",
            "student_id": "11111111-1111-4111-8111-111111111111",
            "text": "hello",
        }
    )
    assert result.status == "ok"
    assert result.payload is not None
    assert result.payload["mastery_touched"] is False
