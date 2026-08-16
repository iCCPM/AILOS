"""AILOS API application package (skeleton)."""

__version__ = "0.1.0"


def health() -> dict[str, str]:
    """Minimal readiness payload for CI smoke."""
    from ailos_domain import __version__ as domain_version

    return {
        "status": "ok",
        "api": __version__,
        "domain": domain_version,
    }
