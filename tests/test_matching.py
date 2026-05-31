"""Tests for the matcher."""

from bookscout.extraction.schemas import BookExtraction
from bookscout.matching.matcher import match


def test_match_finds_correct_book():
    ext = BookExtraction(title="Foundation", author="Isaac Asimov", publisher="Gnome Press")
    result = match(ext)
    assert result.matched
    assert result.book_id == "foundation-1951"
    assert result.publisher_id == "gnome-press"


def test_match_tolerates_misspelling():
    ext = BookExtraction(title="Stranger in a Strang Land", author="Robert Heinlein")
    result = match(ext)
    assert result.matched
    assert result.book_id == "stranger-in-a-strange-land-1961"


def test_match_unknown_title_returns_no_match():
    ext = BookExtraction(title="A Totally Unknown Book", author="Nobody")
    result = match(ext)
    assert not result.matched
    assert result.book_id is None


def test_match_resolves_publisher_even_when_no_book_match():
    ext = BookExtraction(title="Zzzzz Unknown", author="Nobody", publisher="G.P. Putnam's Sons")
    result = match(ext)
    assert not result.matched
    assert result.publisher_id == "putnam"
