"""Empty-suite smoke for CI (TP-01)."""

import pkgutil

import ailos_domain
from ailos_domain import __version__


def test_domain_package_version() -> None:
    assert __version__ == "0.1.0"


def test_no_gamification_modules_in_domain() -> None:
    """Rules: no points / badges / check-in modules at skeleton stage."""
    names = {m.name for m in pkgutil.iter_modules(ailos_domain.__path__)}
    forbidden = {"points", "badges", "checkin", "check_in", "gamification"}
    assert names.isdisjoint(forbidden)
