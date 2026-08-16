"""API smoke tests (TP-01 empty suite)."""

from ailos_api import health


def test_health_ok() -> None:
    payload = health()
    assert payload["status"] == "ok"
    assert payload["api"] == "0.1.0"
    assert payload["domain"] == "0.1.0"
