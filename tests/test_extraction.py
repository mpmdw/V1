"""Tests for extraction JSON parsing and coercion (no model required)."""

import pytest

from bookscout.extraction.extractor import _coerce, parse_extraction_json


def test_parse_plain_json():
    data = parse_extraction_json('{"title": "Foundation", "year": 1951}')
    assert data["title"] == "Foundation"
    assert data["year"] == 1951


def test_parse_fenced_json():
    text = '```json\n{"title": "I, Robot"}\n```'
    assert parse_extraction_json(text)["title"] == "I, Robot"


def test_parse_json_with_surrounding_prose():
    text = 'Here is the result:\n{"title": "Dune"}\nHope that helps!'
    assert parse_extraction_json(text)["title"] == "Dune"


def test_parse_empty_raises():
    with pytest.raises(ValueError):
        parse_extraction_json("   ")


def test_coerce_parses_number_line_first_digit():
    ext = _coerce({"title": "X", "number_line": "1 3 5 7 9 10 8 6 4 2"})
    assert ext.number_line_first_digit == 1


def test_coerce_respects_explicit_first_digit():
    ext = _coerce({"title": "X", "number_line": "2 4 6 8", "number_line_first_digit": 2})
    assert ext.number_line_first_digit == 2


def test_coerce_defaults_bce_indicators_to_empty_list():
    ext = _coerce({"title": "X"})
    assert ext.bce_indicators == []
