"""TP-06: application Command/Query boundary (T-W1) — no business writes."""

from __future__ import annotations

import pytest

from ailos_api.application import (
    CommandNotImplementedError,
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


def test_known_commands_stop_at_boundary_without_domain_write() -> None:
    """AC guard: TP-06 must not implement later-TP Command side-effects."""
    with pytest.raises(CommandNotImplementedError, match="deferred"):
        dispatch_command(
            {
                "command_type": "StartNextAction",
                "student_id": "11111111-1111-4111-8111-111111111111",
                "plan_item_id": None,
            }
        )
    with pytest.raises(CommandNotImplementedError, match="deferred"):
        dispatch_command(
            {
                "command_type": "SendCompanionMessage",
                "student_id": "11111111-1111-4111-8111-111111111111",
                "text": "hello",
            }
        )
