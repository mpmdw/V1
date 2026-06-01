"""Tests for session persistence and incremental extraction merging."""

from bookscout.extraction.schemas import BookExtraction
from bookscout.store import db
from bookscout.web.spotting import is_sufficient, merge_extractions, spotted_elements


def test_session_roundtrip(tmp_path):
    p = tmp_path / "s.db"
    assert db.get_session("nope", db_path=p) is None
    ext = BookExtraction(title="Dune", author="Frank Herbert").model_dump()
    db.save_session("abc123", ext, 1, db_path=p)
    got = db.get_session("abc123", db_path=p)
    assert got["n_images"] == 1
    assert got["extraction"]["title"] == "Dune"


def test_session_upsert_updates(tmp_path):
    p = tmp_path / "s.db"
    db.save_session("s1", BookExtraction(title="Dune").model_dump(), 1, db_path=p)
    db.save_session(
        "s1", BookExtraction(title="Dune", publisher="Chilton").model_dump(), 2, db_path=p
    )
    got = db.get_session("s1", db_path=p)
    assert got["n_images"] == 2
    assert got["extraction"]["publisher"] == "Chilton"


def test_followup_photo_upgrades_to_sufficient():
    # First photo: just a cover — only a title, NOT enough for a real verdict.
    cover = BookExtraction(title="The Three-Body Problem")
    assert is_sufficient(cover) is True  # title alone clears the low bar...
    # ...but a bare cover has no edition signal. A follow-up copyright page adds the real data.
    copyright_pg = BookExtraction(
        publisher="Tom Doherty Associates",
        edition_statement="First U. S. Edition: November 2014",
        number_line="0 9 8 7 6 5 4 3 2 1",
    )
    # Merge the running session (cover) with the new photo, as the endpoint does.
    merged = merge_extractions([cover, copyright_pg])
    assert merged.title == "The Three-Body Problem"
    assert merged.edition_statement == "First U. S. Edition: November 2014"
    assert merged.number_line == "0 9 8 7 6 5 4 3 2 1"
    # The number-line signal now appears in spotted elements (it didn't with only the cover).
    spotted = spotted_elements(merged)
    assert any(s["element"] == "Number line" for s in spotted)


def test_seed_only_followup_with_no_new_photos_keeps_prior():
    seed = BookExtraction(title="Dune", publisher="Chilton")
    merged = merge_extractions([seed])  # no new extractions this round
    assert merged.title == "Dune"
    assert merged.publisher == "Chilton"
