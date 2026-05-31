"""Tests for the judge / verdict decision table."""

from bookscout.extraction.schemas import BookExtraction
from bookscout.matching.schemas import MatchResult
from bookscout.rules.schemas import RuleResult, RuleType
from bookscout.verdict.judge import judge


def _rule(passed: bool) -> RuleResult:
    return RuleResult(
        rule_type=RuleType.REQUIRES_STATEMENT,
        rule_description="Must state First Edition",
        passed=passed,
    )


def _matched() -> MatchResult:
    return MatchResult(
        matched=True, book_id="foundation-1951", publisher_id="gnome-press", confidence=0.95
    )


def test_no_match_is_inconclusive_low_confidence():
    v = judge(BookExtraction(title="Unknown"), MatchResult(matched=False), [])
    assert v.is_first_edition is None
    assert v.confidence == 0.3
    assert v.in_database is False


def test_bce_indicators_force_not_first():
    ext = BookExtraction(title="Foundation", bce_indicators=["Book Club Edition"])
    v = judge(ext, _matched(), [_rule(True)])
    assert v.is_first_edition is False
    assert v.confidence == 0.85


def test_all_rules_pass_is_first_printing():
    ext = BookExtraction(title="Foundation", edition_statement="First Edition")
    v = judge(ext, _matched(), [_rule(True), _rule(True)])
    assert v.is_first_edition is True
    assert v.is_first_printing is True
    assert v.confidence == 0.90
    assert v.value_range == (3000, 15000)


def test_some_rules_fail_is_later_printing():
    ext = BookExtraction(title="Foundation")
    v = judge(ext, _matched(), [_rule(True), _rule(False)])
    assert v.is_first_edition is False
    assert v.confidence == 0.75


def test_matched_but_no_rules_is_inconclusive():
    ext = BookExtraction(title="Foundation")
    v = judge(ext, _matched(), [])
    assert v.is_first_edition is None
    assert v.confidence == 0.5
