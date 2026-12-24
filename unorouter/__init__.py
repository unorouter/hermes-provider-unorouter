"""UnoRouter provider profile for Hermes Agent.

UnoRouter (https://unorouter.com) is an OpenAI-compatible gateway. The model
picker lists only what Hermes can drive: chat models with tool calling and a
context window of at least 64,000 tokens. Any other model id still works when
it is typed.

The model list is public. It is fetched without credentials and kept for the
life of the process. Code on the request path only reads that copy, and an
empty copy is filled in the background.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import threading
import urllib.request
from typing import Any

from providers import register_provider
from providers.base import ProviderProfile

__version__ = "0.1.1"

logger = logging.getLogger(__name__)

BASE_URL = "https://api.unorouter.com/v1"
CATALOG_URL = "https://api.unorouter.com/api/pricing"
MIN_CONTEXT = 64_000

# Hermes goes up to "ultra", which no upstream accepts.
WIRE_EFFORTS = {"ultra": "max"}


def _positive_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None
    return value


class Catalog:
    """Process-wide copy of the public model list, keyed by model id."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._warming = False
        self.models: dict[str, dict[str, Any]] = {}

    def refresh(self, timeout: float = 8.0) -> bool:
        request = urllib.request.Request(
            CATALOG_URL,
            headers={
                "Accept": "application/json",
                "User-Agent": f"hermes-provider-unorouter/{__version__}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                rows = json.loads(response.read().decode())["data"]
            models = {row["model_name"]: _metadata(row) for row in rows}
        except Exception as exc:  # noqa: BLE001 - a catalog failure must never break Hermes
            logger.debug("unorouter: fetching the model list failed: %s", exc)
            return False
        if not models:
            return False
        self.models = models
        return True

    def get(self, model: str | None) -> dict[str, Any]:
        """Metadata of *model*, or an empty dict. Never waits for the network."""
        if not self.models:
            self._warm()
        return self.models.get(model or "", {})

    def _warm(self) -> None:
        with self._lock:
            if self._warming:
                return
            self._warming = True
        threading.Thread(
            target=self._warm_once, name="unorouter-models", daemon=True
        ).start()

    def _warm_once(self) -> None:
        if not self.refresh():
            self._warming = False


def _metadata(row: dict[str, Any]) -> dict[str, Any]:
    raw = row.get("metadata")
    parsed = json.loads(raw) if isinstance(raw, str) and raw else raw
    return parsed if isinstance(parsed, dict) else {}


def _usable(meta: dict[str, Any]) -> bool:
    window = _positive_int(meta.get("contextWindow"))
    outputs = meta.get("outputModalities") or ["text"]
    return (
        meta.get("supportsTools") is True
        and window is not None
        and window >= MIN_CONTEXT
        and outputs == ["text"]
    )


CATALOG = Catalog()


class UnoRouterProfile(ProviderProfile):
    def fetch_models(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 8.0,
    ) -> list[str] | None:
        if not CATALOG.models and not CATALOG.refresh(timeout):
            return None
        return sorted(n for n, meta in CATALOG.models.items() if _usable(meta)) or None

    def get_model_context_length(self, model: str) -> int | None:
        return _positive_int(CATALOG.get(model).get("contextWindow"))

    def build_api_kwargs_extras(
        self,
        *,
        reasoning_config: dict | None = None,
        model: str | None = None,
        **context: Any,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        if not reasoning_config or not CATALOG.get(model).get("isReasoning"):
            return {}, {}
        if reasoning_config.get("enabled", True) is False:
            return {}, {"reasoning_effort": "none"}
        effort = str(reasoning_config.get("effort") or "").strip().lower()
        if not effort:
            return {}, {}
        return {}, {"reasoning_effort": WIRE_EFFORTS.get(effort, effort)}


FIELDS: dict[str, Any] = {
    "name": "unorouter",
    "aliases": ("uno",),
    "display_name": "UnoRouter",
    "description": "UnoRouter (OpenAI-compatible gateway, prepaid and free models)",
    "signup_url": "https://unorouter.com/en/token",
    "env_vars": ("UNOROUTER_API_KEY", "UNOROUTER_BASE_URL"),
    "base_url": BASE_URL,
    "hostname": "api.unorouter.com",
    "auth_type": "api_key",
    "api_mode": "chat_completions",
    "supports_vision": True,
    "default_headers": {"X-Title": "Hermes Agent"},
    "default_aux_model": "deepseek-v4.1-flash",
    # Shown only while the model list cannot be reached.
    "fallback_models": (
        "deepseek-v4.1-flash",
        "glm-5.4",
        "glm-5.3-flash",
        "kimi-k3.1-pro",
    ),
}

# An unknown field raises at import, and the plugin loader then drops the provider silently.
_known = {f.name for f in dataclasses.fields(ProviderProfile)}
unorouter = UnoRouterProfile(**{k: v for k, v in FIELDS.items() if k in _known})

register_provider(unorouter)
