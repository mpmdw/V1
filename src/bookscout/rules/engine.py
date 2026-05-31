"""Rule engine: evaluate publisher first-edition rules against an extraction."""

from __future__ import annotations

from typing import Any

from bookscout.data import get_era_rules
from bookscout.extraction.schemas import BookExtraction
from bookscout.rules.schemas import RuleResult, RuleType


def _eval_requires_statement(ext: BookExtraction, value: Any) -> tuple[bool, str | None]:
    """Edition statement (or raw text) must contain the required phrase."""
    needle = str(value).lower()
    haystacks = [ext.edition_statement, ext.raw_text]
    for h in haystacks:
        if h and needle in h.lower():
            return True, h
    return False, ext.edition_statement


def _eval_number_line_absent(ext: BookExtraction, _value: Any) -> tuple[bool, str | None]:
    """A first edition for this publisher must have NO number line."""
    if ext.number_line:
        return False, ext.number_line
    return True, "no number line present"


def _eval_number_line_starts_with(ext: BookExtraction, value: Any) -> tuple[bool, str | None]:
    """When a number line is present, its first digit must equal the expected value.

    If no number line is present at all, the rule cannot confirm a first printing -> fail.
    """
    if ext.number_line_first_digit is None:
        return False, ext.number_line or "no number line present"
    try:
        expected = int(value)
    except (TypeError, ValueError):
        return False, ext.number_line
    return ext.number_line_first_digit == expected, ext.number_line


def _eval_letter_code(ext: BookExtraction, value: Any) -> tuple[bool, str | None]:
    """A specific letter code must appear on the page (e.g. Scribner's 'A')."""
    code = str(value).strip()
    text = ext.raw_text or ""
    # Look for the code as a standalone token to avoid matching inside words.
    tokens = {t.strip(".,;:()[]") for t in text.replace("\n", " ").split()}
    if code in tokens:
        return True, f"found code '{code}'"
    return False, None


_EVALUATORS = {
    RuleType.REQUIRES_STATEMENT: _eval_requires_statement,
    RuleType.NUMBER_LINE_ABSENT: _eval_number_line_absent,
    RuleType.NUMBER_LINE_STARTS_WITH: _eval_number_line_starts_with,
    RuleType.LETTER_CODE: _eval_letter_code,
}


def evaluate_rules(
    extraction: BookExtraction, publisher_id: str | None, year: int | None
) -> list[RuleResult]:
    """Evaluate all first-edition rules for the publisher/era against the extraction."""
    if not publisher_id:
        return []

    results: list[RuleResult] = []
    for rule in get_era_rules(publisher_id, year):
        try:
            rule_type = RuleType(rule["rule_type"])
        except (KeyError, ValueError):
            continue  # unknown/malformed rule -> skip
        description = rule.get("description", rule_type.value)
        evaluator = _EVALUATORS[rule_type]
        passed, evidence = evaluator(extraction, rule.get("value"))
        explanation = f"{description}: {'PASS' if passed else 'FAIL'}" + (
            f" (evidence: {evidence})" if evidence else ""
        )
        results.append(
            RuleResult(
                rule_type=rule_type,
                rule_description=description,
                passed=passed,
                evidence=str(evidence) if evidence is not None else None,
                explanation=explanation,
            )
        )
    return results
