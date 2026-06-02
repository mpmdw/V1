"""Integration test: a follow-up photo amends the same session's verdict (HTTP layer)."""

import io

from fastapi.testclient import TestClient
from PIL import Image

import bookscout.web.app as appmod
from bookscout.config import settings
from bookscout.extraction.schemas import BookExtraction, ExtractionResult
from bookscout.search.schemas import SearchJudgment


def _png():
    b = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(b, format="PNG")
    b.seek(0)
    return b


def test_cover_then_copyright_page_amends_verdict(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", tmp_path / "s.db")

    calls = {"n": 0}

    def fake_extract(_path):
        calls["n"] += 1
        if calls["n"] == 1:  # photo 1: bare cover, title only
            return ExtractionResult(success=True, extraction=BookExtraction(title="Dune"))
        return ExtractionResult(  # photo 2: copyright page with the edition signal
            success=True,
            extraction=BookExtraction(
                publisher="Chilton", edition_statement="First Edition", number_line="1 2 3 4 5"
            ),
        )

    def fake_search(ext, _spotted):
        if ext.edition_statement:
            return SearchJudgment(
                title=ext.title or "Dune",
                is_first_edition=True,
                confidence=0.9,
                value_low=100,
                value_high=400,
                value_basis="listings",
                explanation="first/first",
            )
        return SearchJudgment(is_first_edition=None, confidence=0.2, explanation="just a cover")

    monkeypatch.setattr(appmod, "extract", fake_extract)
    # The judgment now flows through resolve() -> provider.judge() -> run_search; patch the
    # provider's reference (its alias) so the fake is what actually runs.
    import bookscout.models.provider as provider_mod

    monkeypatch.setattr(provider_mod, "_run_search", fake_search)

    client = TestClient(appmod.app)

    r1 = client.post("/api/identify", files={"files": ("cover.png", _png(), "image/png")}).json()
    assert r1["session_id"]
    assert r1["identification"]["is_first_edition"] is None  # inconclusive on a cover alone
    assert r1["images_analyzed"] == 1

    r2 = client.post(
        "/api/identify",
        files={"files": ("copyright.png", _png(), "image/png")},
        data={"session_id": r1["session_id"]},
    ).json()
    assert r2["session_id"] == r1["session_id"]  # same book session
    assert r2["is_followup"] is True
    assert r2["images_analyzed"] == 2
    assert r2["identification"]["is_first_edition"] is True  # verdict amended
    assert r2["value_estimate"]["low"] == 100
