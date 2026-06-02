"""Model capability layer — the swappable "blackbox" seam.

BookScout's two model-backed steps (read an image → fields; judge fields → verdict) are
exposed here behind a single :class:`ModelProvider` Protocol, tagged with explicit
:class:`ProviderCapabilities`. Today the only implementation is :class:`AnthropicProvider`,
a thin wrapper that delegates to the existing ``extract()`` and ``run_search()`` — so adopting
this layer changes no behavior.

The point is future-proofing: a local, search-less model can be added later by implementing
this Protocol (e.g. ``LocalProvider`` with ``supports_web_search = False``), and the
``resolve()`` orchestrator (``web/resolve.py``) will simply lean on the knowledge DB + rules
ahead of any online call. Nothing in the app should call ``extract()`` / ``run_search()``
directly once it can go through a provider.

Example of a future local provider::

    class LocalProvider:
        capabilities = ProviderCapabilities(supports_vision=True, supports_web_search=False)
        def extract(self, image_path): ...        # local VLM
        def judge(self, extraction, spotted): ...  # local reasoning over knowledge/rules
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

from bookscout.config import settings
from bookscout.extraction import extract as _extract
from bookscout.extraction.schemas import BookExtraction, ExtractionResult
from bookscout.search import run_search as _run_search
from bookscout.search.schemas import SearchJudgment

# Search providers that actually perform web research (vs. an offline/local model).
_WEB_SEARCH_PROVIDERS = frozenset({"anthropic", "openrouter"})


class ProviderCapabilities(BaseModel):
    """What a model provider can do — used by the orchestrator to decide the resolution path."""

    supports_vision: bool = False
    supports_web_search: bool = False


@runtime_checkable
class ModelProvider(Protocol):
    """A swappable model backend: image -> fields, and fields -> sourced judgment."""

    capabilities: ProviderCapabilities

    def extract(self, image_path: Path) -> ExtractionResult:
        """Read one image into structured fields."""
        ...

    def judge(self, extraction: BookExtraction, spotted: list[dict]) -> SearchJudgment:
        """Identify the edition/printing and (when confident) value, with sources."""
        ...


class AnthropicProvider:
    """Default provider: delegates to the existing Claude vision + web-search code.

    Thin wrapper — no behavior change. ``extract`` -> :func:`bookscout.extraction.extract`;
    ``judge`` -> :func:`bookscout.search.run_search`.
    """

    @property
    def capabilities(self) -> ProviderCapabilities:
        # Reflect live config: vision is always available; web search depends on the configured
        # search provider (a future local one would report False here).
        return ProviderCapabilities(
            supports_vision=True,
            supports_web_search=settings.search_provider in _WEB_SEARCH_PROVIDERS,
        )

    def extract(self, image_path: Path) -> ExtractionResult:
        return _extract(image_path)

    def judge(self, extraction: BookExtraction, spotted: list[dict]) -> SearchJudgment:
        return _run_search(extraction, spotted)


# Singleton selector, mirroring get_vlm_client()'s style.
_provider: ModelProvider | None = None


def get_provider() -> ModelProvider:
    """Return the configured model provider (currently always :class:`AnthropicProvider`)."""
    global _provider
    if _provider is None:
        _provider = AnthropicProvider()
    return _provider
