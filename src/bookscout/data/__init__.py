"""Reference data loading for BookScout."""

from bookscout.data.loader import (
    get_book,
    get_era_rules,
    get_publisher,
    get_publisher_by_name,
    load_books,
    load_publishers,
    search_books,
)

__all__ = [
    "load_books",
    "load_publishers",
    "get_book",
    "get_publisher",
    "get_publisher_by_name",
    "get_era_rules",
    "search_books",
]
