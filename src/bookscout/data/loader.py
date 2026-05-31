"""Reference-data loader for books.json and publishers.json.

Loads once and caches. Provides lookup helpers used by the matcher (book search,
publisher-name resolution) and the rule engine (era rule selection).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from thefuzz import fuzz

from bookscout.config import settings


@lru_cache(maxsize=8)
def _load_json(path_str: str) -> dict[str, Any]:
    path = Path(path_str)
    if not path.exists():
        raise FileNotFoundError(
            f"Reference data not found: {path}. Expected books.json / publishers.json in "
            f"{settings.data_dir}."
        )
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def load_books() -> dict[str, Any]:
    """Return the books mapping {book_id: book_record}."""
    return _load_json(str(settings.books_path)).get("books", {})


def load_publishers() -> dict[str, Any]:
    """Return the publishers mapping {publisher_id: publisher_record}."""
    return _load_json(str(settings.publishers_path)).get("publishers", {})


def get_book(book_id: str) -> dict[str, Any] | None:
    """Look up a single book record by id."""
    return load_books().get(book_id)


def get_publisher(publisher_id: str) -> dict[str, Any] | None:
    """Look up a single publisher record by id."""
    return load_publishers().get(publisher_id)


def get_publisher_by_name(name: str | None) -> str | None:
    """Resolve a free-text publisher name (as extracted from an image) to a publisher id.

    Tries, in order: exact (case-insensitive) match on name/aliases, substring containment,
    then fuzzy match above 85.
    """
    if not name:
        return None
    norm = name.strip().lower()
    if not norm:
        return None

    publishers = load_publishers()

    # 1. exact match on canonical name or any alias
    for pid, rec in publishers.items():
        candidates = [rec.get("name", "")] + list(rec.get("aliases", []))
        if any(norm == c.strip().lower() for c in candidates if c):
            return pid

    # 2. substring containment (extracted text often has extra words/location)
    for pid, rec in publishers.items():
        candidates = [rec.get("name", "")] + list(rec.get("aliases", []))
        for c in candidates:
            c_norm = c.strip().lower()
            if c_norm and (c_norm in norm or norm in c_norm):
                return pid

    # 3. fuzzy match
    best_pid, best_score = None, 0
    for pid, rec in publishers.items():
        candidates = [rec.get("name", "")] + list(rec.get("aliases", []))
        for c in candidates:
            if not c:
                continue
            score = fuzz.token_sort_ratio(norm, c.strip().lower())
            if score > best_score:
                best_pid, best_score = pid, score
    return best_pid if best_score >= 85 else None


def get_era_rules(publisher_id: str, year: int | None) -> list[dict[str, Any]]:
    """Return the first-edition rules for the era covering ``year`` (or the first era if
    ``year`` is unknown)."""
    pub = get_publisher(publisher_id)
    if not pub:
        return []
    eras = pub.get("eras", [])
    if not eras:
        return []
    if year is not None:
        for era in eras:
            if era.get("start_year", 0) <= year <= era.get("end_year", 9999):
                return era.get("first_edition_rules", [])
    # fall back to the first era when year is missing or out of range
    return eras[0].get("first_edition_rules", [])


def search_books(title: str | None, author: str | None, limit: int = 5) -> list[tuple[str, float]]:
    """Fuzzy-search books by title (weighted) + author (weighted).

    Returns a list of ``(book_id, score)`` sorted by score descending, score in 0..1.
    """
    books = load_books()
    title_q = (title or "").strip().lower()
    author_q = (author or "").strip().lower()
    tw, aw = settings.title_weight, settings.author_weight

    results: list[tuple[str, float]] = []
    for book_id, rec in books.items():
        title_sim = fuzz.token_sort_ratio(title_q, rec.get("title", "").lower()) / 100.0
        author_sim = fuzz.token_sort_ratio(author_q, rec.get("author", "").lower()) / 100.0
        # If author wasn't extracted, lean entirely on the title to avoid penalizing matches.
        score = tw * title_sim + aw * author_sim if author_q else title_sim
        results.append((book_id, score))

    results.sort(key=lambda x: x[1], reverse=True)
    return results[:limit]
