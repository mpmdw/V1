"""Tests for the model capability layer (provider.py) and the resolve() seam (resolve.py)."""

from bookscout.config import settings
from bookscout.extraction.schemas import BookExtraction, ExtractionResult
from bookscout.models.provider import AnthropicProvider, ModelProvider, get_provider
from bookscout.search.schemas import SearchJudgment
from bookscout.web import resolve as resolve_mod
from bookscout.web.resolve import PATH_ONLINE, resolve


def test_capabilities_reflect_search_provider(monkeypatch):
    p = AnthropicProvider()
    monkeypatch.setattr(settings, "search_provider", "anthropic")
    assert p.capabilities.supports_web_search is True
    assert p.capabilities.supports_vision is True

    monkeypatch.setattr(settings, "search_provider", "openrouter")
    assert p.capabilities.supports_web_search is True

    # A future local/offline provider name reports no web search.
    monkeypatch.setattr(settings, "search_provider", "local")
    assert p.capabilities.supports_web_search is False


def test_get_provider_returns_a_model_provider():
    prov = get_provider()
    assert isinstance(prov, ModelProvider)  # runtime_checkable Protocol
    assert isinstance(prov, AnthropicProvider)


def test_anthropic_provider_judge_delegates_to_run_search(monkeypatch):
    captured = {}

    def fake_run_search(extraction, spotted):
        captured["args"] = (extraction, spotted)
        return SearchJudgment(confidence=0.5, explanation="ok")

    # provider.py imported run_search as _run_search at module load.
    import bookscout.models.provider as provider_mod

    monkeypatch.setattr(provider_mod, "_run_search", fake_run_search)

    ext = BookExtraction(title="Dune")
    spotted = [{"element": "Title", "value": "Dune"}]
    result = AnthropicProvider().judge(ext, spotted)
    assert captured["args"] == (ext, spotted)
    assert result.explanation == "ok"


def test_anthropic_provider_extract_delegates(monkeypatch):
    import bookscout.models.provider as provider_mod

    sentinel = ExtractionResult(success=True, extraction=BookExtraction(title="Dune"))
    monkeypatch.setattr(provider_mod, "_extract", lambda path: sentinel)
    assert AnthropicProvider().extract("/tmp/x.jpg") is sentinel


def test_resolve_falls_through_to_online_when_stubs_empty(monkeypatch):
    # Both cheaper paths are stubs returning None -> provider.judge is used, path == online.
    calls = {"judge": 0}

    class FakeProvider:
        capabilities = None

        def extract(self, image_path):  # pragma: no cover - not used here
            raise NotImplementedError

        def judge(self, extraction, spotted):
            calls["judge"] += 1
            return SearchJudgment(is_first_edition=True, confidence=0.9, explanation="online")

    judgment, path = resolve(BookExtraction(title="Dune"), [], provider=FakeProvider())
    assert path == PATH_ONLINE
    assert calls["judge"] == 1
    assert judgment.explanation == "online"


def test_resolve_uses_knowledge_path_when_lookup_hits(monkeypatch):
    # When the (future) knowledge stub returns a hit, online is skipped.
    hit = SearchJudgment(is_first_edition=True, confidence=0.95, explanation="from knowledge")
    monkeypatch.setattr(resolve_mod, "_knowledge_lookup", lambda merged: hit)

    class BoomProvider:
        capabilities = None

        def extract(self, image_path):  # pragma: no cover
            raise NotImplementedError

        def judge(self, extraction, spotted):  # pragma: no cover - must NOT be called
            raise AssertionError("online judge should not be called on a knowledge hit")

    judgment, path = resolve(BookExtraction(title="Dune"), [], provider=BoomProvider())
    assert path == "knowledge"
    assert judgment.explanation == "from knowledge"
