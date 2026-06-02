"""Tests for per-image provenance and the analysis_log block (PR-3b)."""

from bookscout.extraction.schemas import BookExtraction
from bookscout.search.schemas import SearchJudgment, Source
from bookscout.web.spotting import merge_with_provenance, spotted_elements
from bookscout.web.synthesize import build_analysis_log


def test_merge_with_provenance_tracks_source_image():
    cover = BookExtraction(title="Dune", author="Frank Herbert", image_type="cover")
    cpage = BookExtraction(
        publisher="Chilton",
        edition_statement="First Edition",
        number_line="1 2 3 4 5",
        image_type="copyright_page",
    )
    merged, prov = merge_with_provenance([cover, cpage])
    # title/author came from photo 0; publisher/edition/number_line from photo 1.
    assert prov["title"] == 0
    assert prov["author"] == 0
    assert prov["publisher"] == 1
    assert prov["edition_statement"] == 1
    assert prov["number_line"] == 1
    assert merged.title == "Dune"
    assert merged.publisher == "Chilton"


def test_merge_extractions_back_compat_wrapper():
    # The old API still returns just the merged extraction.
    from bookscout.web.spotting import merge_extractions

    merged = merge_extractions([BookExtraction(title="Dune")])
    assert isinstance(merged, BookExtraction)
    assert merged.title == "Dune"


def test_analysis_log_has_expected_shape():
    cover = BookExtraction(title="Dune", image_type="cover")
    cpage = BookExtraction(
        publisher="Chilton", edition_statement="First Edition", image_type="copyright_page"
    )
    merged, prov = merge_with_provenance([cover, cpage])
    spotted = spotted_elements(merged)
    judgment = SearchJudgment(
        is_first_edition=True,
        confidence=0.9,
        explanation="first/first",
        sources=[Source(title="ABE", url="https://abebooks.com")],
    )
    log = build_analysis_log(
        [cover, cpage],
        prov,
        merged,
        spotted,
        judgment,
        timing_ms={"extract": 1234.5, "resolve": 6789.0},
        resolution_path="online",
        model_id="claude-sonnet-4-6",
        capabilities={"supports_vision": True, "supports_web_search": True},
    )
    # Top-level keys present.
    for key in ("images", "field_provenance", "signals", "agent", "resolution_path", "timing_ms"):
        assert key in log
    assert log["resolution_path"] == "online"
    assert log["field_provenance"]["publisher"] == 1
    # Per-image record carries type + the fields that image yielded.
    img0 = next(i for i in log["images"] if i["index"] == 0)
    assert img0["image_type"] == "cover"
    assert "title" in img0["fields_found"]
    # Agent block surfaces model + source count.
    assert log["agent"]["model_id"] == "claude-sonnet-4-6"
    assert log["agent"]["n_sources"] == 1
    assert log["timing_ms"]["extract"] == 1234.5


def test_analysis_log_handles_no_judgment():
    ext = BookExtraction(title="Dune", image_type="cover")
    merged, prov = merge_with_provenance([ext])
    log = build_analysis_log(
        [ext],
        prov,
        merged,
        spotted_elements(merged),
        None,
        timing_ms={},
        resolution_path="none",
        model_id="x",
    )
    assert log["agent"]["n_sources"] == 0
    assert log["resolution_path"] == "none"
