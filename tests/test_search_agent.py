"""Tests for the search agent's offline behavior (no network)."""

from bookscout.config import settings
from bookscout.extraction.schemas import BookExtraction
from bookscout.search import run_search
from bookscout.search.agent import _build_user_prompt, _judgment_from_json


def test_judgment_from_json_maps_fields():
    data = {
        "title": "Dune",
        "is_first_edition": True,
        "confidence": 0.7,
        "value_low": 2000,
        "value_high": 9000,
        "sources": [{"title": "Heritage", "url": "https://ha.com"}],
    }
    j = _judgment_from_json(data, "{}")
    assert j.title == "Dune"
    assert j.is_first_edition is True
    assert j.value_high == 9000
    assert j.sources[0].url == "https://ha.com"


def test_confidence_accepts_word_and_percent():
    from bookscout.search.agent import _parse_confidence

    assert _parse_confidence("HIGH") == 0.85
    assert _parse_confidence("low") == 0.3
    assert _parse_confidence(85) == 0.85  # 0..100 scale
    assert _parse_confidence(0.7) == 0.7
    assert _parse_confidence("nonsense") == 0.0


def test_stringy_values_are_coerced():
    data = {
        "confidence": "HIGH",
        "value_low": "$1,200",
        "value_high": "3000",
        "year": "2014",
        "is_first_edition": "yes",  # not a real bool -> None
    }
    j = _judgment_from_json(data, "{}")
    assert j.confidence == 0.85
    assert j.value_low == 1200
    assert j.value_high == 3000
    assert j.year == 2014
    assert j.is_first_edition is None


def test_long_explanation_is_truncated():
    j = _judgment_from_json({"explanation": "x" * 1000}, "{}")
    assert len(j.explanation) <= 401


def test_user_prompt_includes_signals():
    ext = BookExtraction(title="Dune", publisher="Chilton", number_line="1 2 3 4 5")
    spotted = [{"element": "Number line", "value": "1 2 3 4 5", "significance": "first printing"}]
    prompt = _build_user_prompt(ext, spotted)
    assert "Dune" in prompt
    assert "Number line" in prompt


def test_run_search_without_key_returns_error(monkeypatch):
    monkeypatch.setattr(settings, "search_provider", "openrouter")
    monkeypatch.setattr(settings, "openrouter_api_key", None)
    j = run_search(BookExtraction(title="Dune"), [])
    assert j.error is not None
    assert j.confidence == 0.0
