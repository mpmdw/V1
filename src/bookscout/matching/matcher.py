"""Matcher: BookExtraction -> MatchResult against the reference database."""

from __future__ import annotations

from bookscout.config import settings
from bookscout.data import get_book, get_publisher_by_name, search_books
from bookscout.extraction.schemas import BookExtraction
from bookscout.matching.schemas import MatchResult


def match(extraction: BookExtraction) -> MatchResult:
    """Find the best book match for an extraction.

    Resolves the publisher independently of the book match, so the rule engine can run on
    publisher even when the title isn't in the database.
    """
    publisher_id = get_publisher_by_name(extraction.publisher)

    ranked = search_books(extraction.title, extraction.author)
    if not ranked:
        return MatchResult(
            matched=False,
            publisher_id=publisher_id,
            confidence=0.0,
            match_details="No books in reference database.",
        )

    best_id, best_score = ranked[0]
    if best_score < settings.match_threshold:
        return MatchResult(
            matched=False,
            publisher_id=publisher_id,
            confidence=best_score,
            match_details=(
                f"Best candidate '{best_id}' scored {best_score:.2f}, "
                f"below threshold {settings.match_threshold:.2f}."
            ),
        )

    book = get_book(best_id) or {}
    # Prefer the publisher recorded for the matched book's first edition; fall back to the
    # publisher resolved from the extracted text.
    book_publisher = book.get("first_edition", {}).get("publisher")
    resolved_publisher = book_publisher or publisher_id

    return MatchResult(
        matched=True,
        book_id=best_id,
        publisher_id=resolved_publisher,
        confidence=best_score,
        match_details=f"Matched '{best_id}' with score {best_score:.2f}.",
    )
