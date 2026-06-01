"""Tests for deterministic spotting + number-line signal (incl. the descending-line fix)."""

from bookscout.extraction.schemas import BookExtraction
from bookscout.web.spotting import (
    is_sufficient,
    merge_extractions,
    number_line_signal,
    spotted_elements,
)


def test_number_line_ascending_indicates_first():
    lowest, first, _ = number_line_signal("1 3 5 7 9 10 8 6 4 2", 1)
    assert lowest == 1
    assert first is True


def test_number_line_descending_is_not_first():
    # Naive "first character is 1" would wrongly say first printing; min-based logic fixes it.
    lowest, first, _ = number_line_signal("10 9 8 7 6 5 4 3 2", None)
    assert lowest == 2
    assert first is False


def test_number_line_second_printing_starts_at_2():
    lowest, first, _ = number_line_signal("2 3 4 5 6 7 8 9", 2)
    assert lowest == 2
    assert first is False


def test_number_line_with_zero_meaning_ten_is_first():
    # "0" in a number line means 10; a 1 is present, so this is a first printing.
    lowest, first, _ = number_line_signal("1 2 3 4 5 6 7 8 9 0", 1)
    assert first is True


def test_number_line_zero_without_one_is_later_printing():
    # 0 represents 10, so a line "0 9 8 7 6 5 4 3 2" (no 1) is a later printing, lowest=2.
    lowest, first, _ = number_line_signal("0 9 8 7 6 5 4 3 2", None)
    assert first is False
    assert lowest == 2


def test_number_line_absent():
    lowest, first, note = number_line_signal(None)
    assert lowest is None and first is None
    assert "No number line" in note


def test_merge_prefers_first_non_empty():
    a = BookExtraction(title="Dune", raw_text="page one")
    b = BookExtraction(author="Frank Herbert", publisher="Chilton", raw_text="page two")
    merged = merge_extractions([a, b])
    assert merged.title == "Dune"
    assert merged.author == "Frank Herbert"
    assert merged.publisher == "Chilton"
    assert "page one" in merged.raw_text and "page two" in merged.raw_text


def test_sufficiency():
    assert is_sufficient(BookExtraction(title="Dune")) is True
    assert is_sufficient(BookExtraction(number_line="1 2 3")) is True
    assert is_sufficient(BookExtraction()) is False
    assert is_sufficient(BookExtraction(raw_text="hi")) is False


def test_spotted_elements_includes_number_line_note():
    ext = BookExtraction(title="Dune", number_line="10 9 8 7 6 5 4 3 2")
    spotted = spotted_elements(ext)
    nl = [s for s in spotted if s["element"] == "Number line"]
    assert nl and "later printing" in nl[0]["significance"]
