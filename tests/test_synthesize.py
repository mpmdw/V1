"""Tests for response synthesis: value gating and insufficient-evidence handling."""

from bookscout.extraction.schemas import BookExtraction
from bookscout.search.schemas import SearchJudgment, Source
from bookscout.web.spotting import spotted_elements
from bookscout.web.synthesize import build_response


def test_insufficient_returns_no_value():
    resp = build_response(BookExtraction(), [], False, None)
    assert resp["sufficient_evidence"] is False
    assert resp["value_estimate"] is None


def test_cover_only_caps_confidence_and_voids_edition():
    # The British-first-from-a-cover case: model over-claims, code must rein it in.
    ext = BookExtraction(
        title="The Three-Body Problem",
        author="Liu Cixin",
        image_type="cover",
        image_types_seen=["cover"],
    )
    over = SearchJudgment(
        title="The Three-Body Problem",
        is_first_edition=True,
        confidence=0.65,
        value_low=200,
        value_high=900,
        value_basis="listings",
        explanation="Looks like the first edition.",
    )
    resp = build_response(ext, spotted_elements(ext), True, over)
    assert resp["identification"]["is_first_edition"] is None  # edition claim voided
    assert resp["identification"]["confidence"] <= 0.4  # confidence capped
    assert resp["value_estimate"] is None  # no value from a cover
    assert any("copyright page" in s.lower() for s in resp["suggestions"])
    assert any("copyright page" in c.lower() for c in resp["caveats"])


def test_copyright_page_present_allows_full_verdict():
    ext = BookExtraction(
        title="The Three-Body Problem",
        publisher="Tor",
        edition_statement="First U. S. Edition: November 2014",
        number_line="0 9 8 7 6 5 4 3 2 1",
        image_type="copyright_page",
        image_types_seen=["cover", "copyright_page"],
    )
    j = SearchJudgment(
        title="The Three-Body Problem",
        is_first_edition=True,
        confidence=0.92,
        value_low=100,
        value_high=400,
        value_basis="listings",
        explanation="true first/first",
    )
    resp = build_response(ext, spotted_elements(ext), True, j)
    assert resp["identification"]["is_first_edition"] is True  # not gated
    assert resp["identification"]["confidence"] == 0.92
    assert resp["value_estimate"]["low"] == 100


def test_limitation_page_counts_as_edition_evidence():
    ext = BookExtraction(
        title="Some Fine Press Book",
        limitation_statement="No. 1 of 250",
        image_type="limitation_page",
        image_types_seen=["limitation_page"],
    )
    j = SearchJudgment(is_first_edition=True, confidence=0.8, explanation="signed limited")
    resp = build_response(ext, spotted_elements(ext), True, j)
    # A limitation page IS edition evidence, so the verdict is NOT gated away.
    assert resp["identification"]["is_first_edition"] is True


def test_high_confidence_includes_value():
    ext = BookExtraction(title="Dune", edition_statement="First Edition", number_line="1 2 3 4 5")
    j = SearchJudgment(
        title="Dune",
        is_first_edition=True,
        confidence=0.8,
        value_low=1000,
        value_high=5000,
        value_basis="dealer listings",
        explanation="Chilton 1965 first state.",
        sources=[Source(title="ABE", url="https://abebooks.com")],
    )
    resp = build_response(ext, spotted_elements(ext), True, j)
    assert resp["value_estimate"]["low"] == 1000
    assert resp["value_estimate"]["high"] == 5000
    assert resp["sources"][0]["url"] == "https://abebooks.com"


def test_low_confidence_withholds_value():
    # Has edition evidence (a copyright page) but the agent was only 20% sure -> value withheld.
    ext = BookExtraction(
        title="Dune",
        edition_statement="First Edition",
        image_type="copyright_page",
        image_types_seen=["copyright_page"],
    )
    j = SearchJudgment(confidence=0.2, value_low=1000, value_high=5000)
    resp = build_response(ext, spotted_elements(ext), True, j)
    assert resp["value_estimate"] is None
    assert any("withheld" in c for c in resp["caveats"])


def test_search_error_degrades_gracefully():
    ext = BookExtraction(title="Dune", number_line="2 3 4 5")
    j = SearchJudgment(error="ANTHROPIC_API_KEY not set for the search agent.")
    resp = build_response(ext, spotted_elements(ext), True, j)
    assert resp["value_estimate"] is None
    # Local number-line hint still surfaces.
    assert resp["identification"]["printing_guess"] == "Later printing"


def test_insufficient_suggests_what_to_photograph():
    resp = build_response(BookExtraction(), [], False, None)
    assert resp["suggestions"]
    assert any("title page" in s.lower() for s in resp["suggestions"])


def test_search_error_includes_suggestions():
    ext = BookExtraction(title="Dune")  # missing publisher/year/edition
    j = SearchJudgment(error="search unavailable")
    resp = build_response(ext, spotted_elements(ext), True, j)
    assert resp["suggestions"]


def test_confident_first_edition_has_no_suggestions():
    ext = BookExtraction(
        title="Dune",
        author="Frank Herbert",
        publisher="Chilton",
        year=1965,
        edition_statement="First Edition",
        number_line="1 2 3 4 5",
        price="$5.95",
    )
    j = SearchJudgment(
        title="Dune",
        is_first_edition=True,
        confidence=0.8,
        value_low=1000,
        value_high=5000,
        value_basis="listings",
    )
    resp = build_response(ext, spotted_elements(ext), True, j)
    assert resp["suggestions"] == []
