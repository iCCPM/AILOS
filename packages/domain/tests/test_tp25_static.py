"""Static / architecture checks for TP-25 (no DB required)."""

from __future__ import annotations

from pathlib import Path

from ailos_domain.ai.architecture import scan_ai_forbidden_imports


def test_sql_migrations_forbid_mastery_percent() -> None:
    root = Path(__file__).resolve().parents[3] / "apps" / "api" / "migrations"
    assert root.is_dir()
    texts = [p.read_text(encoding="utf-8") for p in root.glob("*.sql")]
    assert texts
    for text in texts:
        assert "mastery_percent" not in text


def test_emotion_state_no_ai_direct_write_import() -> None:
    """Iron rule: AI package must not import EmotionService write path."""
    assert scan_ai_forbidden_imports() == []


def test_projections_refuse_non_rule_emotion_source() -> None:
    from datetime import UTC, datetime
    from uuid import uuid4

    import pytest

    from ailos_domain.events.envelope import EventEnvelope
    from ailos_domain.events.projections import _project_emotion
    from ailos_domain.fixtures import STUDENT_A_ID

    class _FakeConn:
        def execute(self, *_a, **_k):  # noqa: ANN001
            raise AssertionError("must not write emotion_state for illegal source")

    event = EventEnvelope.create(
        event_type="EmotionStateUpdated",
        student_id=STUDENT_A_ID,
        producer_context="rogue-ai",
        payload={
            "source": "ai_direct",
            "dims": {
                "confidence": 0.9,
                "frustration": 0.1,
                "anxiety": 0.1,
                "boredom": 0.1,
                "engagement": 0.9,
            },
        },
        event_id=uuid4(),
        occurred_at=datetime(2026, 8, 16, 12, 0, tzinfo=UTC),
    )
    with pytest.raises(ValueError, match="refuses source"):
        _project_emotion(_FakeConn(), event)  # type: ignore[arg-type]
