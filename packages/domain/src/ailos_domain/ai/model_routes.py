"""Model route config — role × capability → provider/model (TP-28 / TP-31).

Infrastructure only: no domain events, no Evidence. API keys live in a separate
key store; routes hold ``api_key_ref`` only. Masked previews never include the
full secret. Audit hashes must never hash the raw key as prompt/output.

TP-31: non-stub providers call OpenAI-compatible chat completions; failures
raise ``ProviderError`` (no silent stub fallback). CI keeps ``force_stub=True``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from ailos_domain.ai.errors import ProviderError
from ailos_domain.ai.openai_compatible import (
    PROVIDER_OPENAI_COMPATIBLE,
    OpenAICompatibleClient,
    sanitize_secret,
)
from ailos_domain.ai.ports import CapabilityAwareStubRouter
from ailos_domain.ai.registry import AICapability, AIRole

DEFAULT_PROVIDER = "stub"
DEFAULT_MODEL_ID = "stub-model:v1"


def mask_api_key(raw: str | None) -> str | None:
    """Show first/last 4 chars only; short secrets become fully masked."""
    if raw is None:
        return None
    text = str(raw)
    if not text:
        return None
    if len(text) <= 8:
        return "*" * len(text)
    return f"{text[:4]}…{text[-4:]}"


@dataclass(frozen=True, slots=True)
class ModelRouteEntry:
    role: str
    capability: str | None
    provider: str = DEFAULT_PROVIDER
    model_id: str = DEFAULT_MODEL_ID
    endpoint: str | None = None
    api_key_ref: str | None = None

    def route_key(self) -> str:
        cap = self.capability if self.capability else ""
        return f"{self.role}|{cap}"

    def to_public_dict(self, *, api_key_masked: str | None = None) -> dict[str, Any]:
        return {
            "role": self.role,
            "capability": self.capability,
            "provider": self.provider,
            "model_id": self.model_id,
            "endpoint": self.endpoint,
            "api_key_ref": self.api_key_ref,
            "api_key_masked": api_key_masked,
        }


@dataclass
class ApiKeyStore:
    """Local API key vault — never log or put raw values into events/audit."""

    _secrets: dict[str, str] = field(default_factory=dict)

    def put(self, raw: str, *, key_ref: str | None = None) -> str:
        ref = key_ref or f"key-{uuid4().hex[:12]}"
        self._secrets[ref] = raw
        return ref

    def get(self, key_ref: str | None) -> str | None:
        if not key_ref:
            return None
        return self._secrets.get(key_ref)

    def masked(self, key_ref: str | None) -> str | None:
        return mask_api_key(self.get(key_ref))

    def clear(self) -> None:
        self._secrets.clear()


def default_model_routes() -> list[ModelRouteEntry]:
    """Seed one stub route per role (+ capability variants used in CI)."""
    routes: list[ModelRouteEntry] = []
    for role in AIRole:
        routes.append(
            ModelRouteEntry(
                role=role.value,
                capability=None,
                provider=DEFAULT_PROVIDER,
                model_id=DEFAULT_MODEL_ID,
            )
        )
    for role, cap in (
        (AIRole.TEACHER, AICapability.OCR_ANALYSIS),
        (AIRole.EXAMINER, AICapability.GENERATING),
        (AIRole.EXAMINER, AICapability.REVIEWING),
        (AIRole.TEACHER, AICapability.DIAGNOSING),
    ):
        routes.append(
            ModelRouteEntry(
                role=role.value,
                capability=cap.value,
                provider=DEFAULT_PROVIDER,
                model_id=DEFAULT_MODEL_ID,
            )
        )
    return routes


@dataclass
class ModelRouteStore:
    """In-process route table; upsert by role×capability."""

    routes: dict[str, ModelRouteEntry] = field(default_factory=dict)
    keys: ApiKeyStore = field(default_factory=ApiKeyStore)

    def __post_init__(self) -> None:
        if not self.routes:
            for entry in default_model_routes():
                self.routes[entry.route_key()] = entry

    def resolve(self, role: str, capability: str | None) -> ModelRouteEntry:
        key = f"{role}|{capability or ''}"
        if key in self.routes:
            return self.routes[key]
        # Fall back to dialogue route for the role.
        dialogue = f"{role}|"
        if dialogue in self.routes:
            return self.routes[dialogue]
        return ModelRouteEntry(
            role=role,
            capability=capability,
            provider=DEFAULT_PROVIDER,
            model_id=DEFAULT_MODEL_ID,
        )

    def upsert(
        self,
        *,
        role: str,
        capability: str | None,
        provider: str,
        model_id: str,
        endpoint: str | None = None,
        api_key: str | None = None,
        api_key_ref: str | None = None,
    ) -> ModelRouteEntry:
        ref = api_key_ref
        if api_key is not None and str(api_key).strip():
            ref = self.keys.put(str(api_key), key_ref=api_key_ref or ref)
        entry = ModelRouteEntry(
            role=role,
            capability=capability,
            provider=provider,
            model_id=model_id,
            endpoint=endpoint,
            api_key_ref=ref,
        )
        self.routes[entry.route_key()] = entry
        return entry

    def list_public(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for entry in sorted(self.routes.values(), key=lambda e: e.route_key()):
            out.append(
                entry.to_public_dict(api_key_masked=self.keys.masked(entry.api_key_ref))
            )
        return out

    def reset(self) -> None:
        self.keys.clear()
        self.routes.clear()
        for entry in default_model_routes():
            self.routes[entry.route_key()] = entry


@dataclass
class ConfigurableModelRouter:
    """ModelRouter that reads ModelRouteStore on every ``complete`` (TP-28/31).

    Default / CI (``force_stub=True``): never opens a network socket.
    Live: ``provider=openai_compatible`` + ``force_stub=False`` → real call.
    Failures raise ``ProviderError`` — never silently fall back to stub.
    """

    store: ModelRouteStore
    stub: CapabilityAwareStubRouter = field(
        default_factory=lambda: CapabilityAwareStubRouter(model_id=DEFAULT_MODEL_ID)
    )
    force_stub: bool = True
    live: OpenAICompatibleClient = field(default_factory=OpenAICompatibleClient)
    _last_model_id: str = DEFAULT_MODEL_ID

    @property
    def model_id(self) -> str:
        return self._last_model_id

    def complete(
        self,
        *,
        role: str,
        capability: str | None,
        prompt: Mapping[str, Any],
    ) -> Mapping[str, Any] | str:
        route = self.store.resolve(role, capability)
        self._last_model_id = route.model_id
        if self.force_stub or route.provider == DEFAULT_PROVIDER:
            self.stub.model_id = route.model_id
            return self.stub.complete(role=role, capability=capability, prompt=prompt)

        if route.provider != PROVIDER_OPENAI_COMPATIBLE:
            raise ProviderError(
                f"unsupported provider {route.provider!r}",
                category="config",
                provider=route.provider,
            )

        secret = self.store.keys.get(route.api_key_ref)
        if not route.endpoint or not str(route.endpoint).strip():
            raise ProviderError(
                "openai_compatible route requires endpoint",
                category="config",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        if not secret:
            raise ProviderError(
                "openai_compatible route requires api key",
                category="config",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            )
        try:
            return self.live.complete(
                endpoint=str(route.endpoint),
                model_id=route.model_id,
                api_key=secret,
                prompt=prompt,
                role=role,
                capability=capability,
            )
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001 — surface as provider failure
            raise ProviderError(
                sanitize_secret(f"provider call failed: {exc}", secret),
                category="network",
                provider=PROVIDER_OPENAI_COMPATIBLE,
            ) from exc

    def test_connection(
        self, *, role: str, capability: str | None
    ) -> dict[str, Any]:
        """Settings「连接测试」— stub mode when forced/stub provider; else live probe."""
        route = self.store.resolve(role, capability)
        masked = self.store.keys.masked(route.api_key_ref)
        base = {
            "provider": route.provider,
            "model_id": route.model_id,
            "endpoint": route.endpoint,
            "api_key_masked": masked,
        }
        if self.force_stub or route.provider == DEFAULT_PROVIDER:
            return {
                **base,
                "ok": True,
                "mode": "stub",
                "detail": "connection_test_stub_ok",
            }

        if route.provider != PROVIDER_OPENAI_COMPATIBLE:
            return {
                **base,
                "ok": False,
                "mode": "live",
                "error_category": "config",
                "detail": f"unsupported provider {route.provider!r}",
            }

        secret = self.store.keys.get(route.api_key_ref)
        if not route.endpoint or not str(route.endpoint).strip():
            return {
                **base,
                "ok": False,
                "mode": "live",
                "error_category": "config",
                "detail": "openai_compatible route requires endpoint",
            }
        if not secret:
            return {
                **base,
                "ok": False,
                "mode": "live",
                "error_category": "config",
                "detail": "openai_compatible route requires api key",
            }
        try:
            probe = self.live.probe(
                endpoint=str(route.endpoint),
                model_id=route.model_id,
                api_key=secret,
            )
            return {
                **base,
                "ok": True,
                "mode": "live",
                "http_status": probe.get("http_status"),
                "latency_ms": probe.get("latency_ms"),
                "detail": probe.get("detail", "connection_test_live_ok"),
            }
        except ProviderError as exc:
            return {
                **base,
                "ok": False,
                "mode": "live",
                "http_status": exc.http_status,
                "error_category": exc.category,
                "detail": sanitize_secret(exc.detail, secret),
            }


def assert_no_secret_in_text(text: str, secrets: Mapping[str, str]) -> None:
    """Test helper: fail if any stored API key appears in ``text``."""
    for ref, secret in secrets.items():
        if secret and secret in text:
            raise AssertionError(f"api key for {ref} leaked into text")
