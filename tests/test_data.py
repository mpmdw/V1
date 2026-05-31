"""Tests for the reference-data loader."""

from bookscout.data import loader


def test_publishers_load_and_contain_slice():
    pubs = loader.load_publishers()
    assert "gnome-press" in pubs
    assert "putnam" in pubs


def test_books_load_with_expected_count():
    books = loader.load_books()
    assert len(books) >= 10
    assert "foundation-1951" in books


def test_get_book_returns_record():
    book = loader.get_book("foundation-1951")
    assert book is not None
    assert book["title"] == "Foundation"
    assert book["first_edition"]["publisher"] == "gnome-press"


def test_publisher_alias_resolution():
    assert loader.get_publisher_by_name("Gnome Press") == "gnome-press"
    assert loader.get_publisher_by_name("GNOME PRESS, Inc.") == "gnome-press"
    assert loader.get_publisher_by_name("Putnam") == "putnam"
    # extracted text with extra location words should still resolve via containment
    assert loader.get_publisher_by_name("G.P. Putnam's Sons, New York") == "putnam"


def test_publisher_unknown_name_returns_none():
    assert loader.get_publisher_by_name("Random House") is None
    assert loader.get_publisher_by_name(None) is None


def test_search_books_finds_correct_book():
    results = loader.search_books("Foundation", "Isaac Asimov")
    assert results[0][0] == "foundation-1951"
    assert results[0][1] > 0.7


def test_search_books_tolerates_misspelling():
    results = loader.search_books("Forndation", "Isaac Asimov")
    assert results[0][0] == "foundation-1951"


def test_get_era_rules_selects_by_year():
    rules = loader.get_era_rules("gnome-press", 1951)
    rule_types = {r["rule_type"] for r in rules}
    assert "REQUIRES_STATEMENT" in rule_types
    assert "NUMBER_LINE_ABSENT" in rule_types
