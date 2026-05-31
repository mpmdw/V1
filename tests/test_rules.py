"""Tests for the rule engine."""

from bookscout.extraction.schemas import BookExtraction
from bookscout.rules.engine import evaluate_rules


def _passed_map(results):
    return {r.rule_type.value: r.passed for r in results}


def test_gnome_first_edition_passes_all_rules():
    ext = BookExtraction(
        title="Foundation",
        edition_statement="First Edition",
        number_line=None,
    )
    results = evaluate_rules(ext, "gnome-press", 1951)
    passed = _passed_map(results)
    assert passed["REQUIRES_STATEMENT"] is True
    assert passed["NUMBER_LINE_ABSENT"] is True


def test_gnome_later_printing_fails_on_number_line():
    ext = BookExtraction(
        title="Foundation",
        edition_statement="First Edition",
        number_line="2 3 4 5",
        number_line_first_digit=2,
    )
    results = evaluate_rules(ext, "gnome-press", 1951)
    passed = _passed_map(results)
    assert passed["NUMBER_LINE_ABSENT"] is False


def test_putnam_first_printing_number_line_starts_with_1():
    ext = BookExtraction(
        title="Starship Troopers",
        edition_statement="First Edition",
        number_line="1 2 3 4 5 6 7 8 9",
        number_line_first_digit=1,
    )
    results = evaluate_rules(ext, "putnam", 1959)
    passed = _passed_map(results)
    assert passed["REQUIRES_STATEMENT"] is True
    assert passed["NUMBER_LINE_STARTS_WITH"] is True


def test_putnam_later_printing_number_line_starts_with_2():
    ext = BookExtraction(
        title="Starship Troopers",
        edition_statement="First Edition",
        number_line="2 3 4 5 6 7 8 9",
        number_line_first_digit=2,
    )
    results = evaluate_rules(ext, "putnam", 1959)
    passed = _passed_map(results)
    assert passed["NUMBER_LINE_STARTS_WITH"] is False


def test_requires_statement_missing_fails():
    ext = BookExtraction(title="X", edition_statement=None, raw_text="Copyright 1951")
    results = evaluate_rules(ext, "gnome-press", 1951)
    passed = _passed_map(results)
    assert passed["REQUIRES_STATEMENT"] is False


def test_no_publisher_returns_no_rules():
    ext = BookExtraction(title="X")
    assert evaluate_rules(ext, None, None) == []
