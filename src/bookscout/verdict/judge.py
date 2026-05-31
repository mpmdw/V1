"""Judge: synthesize a Verdict from extraction + match + rules."""

from __future__ import annotations

from bookscout.data import get_book
from bookscout.extraction.schemas import BookExtraction
from bookscout.matching.schemas import MatchResult
from bookscout.rules.schemas import RuleResult
from bookscout.verdict.schemas import Verdict


def _value_range(book: dict | None) -> tuple[int, int] | None:
    if not book:
        return None
    vr = book.get("first_edition", {}).get("value_range")
    if isinstance(vr, (list, tuple)) and len(vr) == 2:
        return (int(vr[0]), int(vr[1]))
    return None


def judge(
    extraction: BookExtraction,
    match: MatchResult,
    rules: list[RuleResult],
) -> Verdict:
    """Apply the decision table to produce a final verdict."""
    rules_passed = [r.rule_description for r in rules if r.passed]
    rules_failed = [r.rule_description for r in rules if not r.passed]
    warnings: list[str] = []

    # --- No database match: we cannot apply publisher rules with confidence ---
    if not match.matched:
        return Verdict(
            book_id=None,
            title=extraction.title,
            author=extraction.author,
            publisher=extraction.publisher,
            year=extraction.year,
            is_first_edition=None,
            is_first_printing=None,
            confidence=0.3,
            explanation=(
                "Book not found in reference database; cannot confirm edition. "
                + match.match_details
            ),
            warnings=["Not in reference database"],
            in_database=False,
        )

    book = get_book(match.book_id) if match.book_id else None
    fe = (book or {}).get("first_edition", {})
    base = dict(
        book_id=match.book_id,
        title=(book or {}).get("title") or extraction.title,
        author=(book or {}).get("author") or extraction.author,
        publisher=match.publisher_id,
        year=fe.get("year") or extraction.year,
        value_range=_value_range(book),
        rules_passed=rules_passed,
        rules_failed=rules_failed,
        in_database=True,
    )

    # --- Book Club Edition indicators: definitively not a first edition ---
    if extraction.bce_indicators:
        warnings.append(f"BCE indicators: {', '.join(extraction.bce_indicators)}")
        return Verdict(
            **base,
            is_first_edition=False,
            is_first_printing=False,
            confidence=0.85,
            explanation="Book Club Edition indicators present — not a first edition.",
            warnings=warnings,
        )

    # --- No applicable rules for this publisher/era ---
    if not rules:
        warnings.append("No publisher rules available for this era; verdict is inconclusive.")
        return Verdict(
            **base,
            is_first_edition=None,
            is_first_printing=None,
            confidence=0.5,
            explanation="Matched a known book but no publisher rules were available to apply.",
            warnings=warnings,
        )

    # --- All rules pass: first edition, first printing ---
    if not rules_failed:
        return Verdict(
            **base,
            is_first_edition=True,
            is_first_printing=True,
            confidence=0.90,
            explanation="All publisher first-edition rules passed.",
            warnings=warnings,
        )

    # --- Some rules fail: later printing ---
    return Verdict(
        **base,
        is_first_edition=False,
        is_first_printing=False,
        confidence=0.75,
        explanation=(
            f"{len(rules_failed)} of {len(rules)} first-edition rules failed — "
            "likely a later printing."
        ),
        warnings=warnings,
    )
