"""Lightweight persistence (SQLite text store) for submissions and sessions."""

from bookscout.store.db import (
    get_session,
    init_db,
    list_submissions,
    save_session,
    save_submission,
)

__all__ = [
    "init_db",
    "save_submission",
    "list_submissions",
    "get_session",
    "save_session",
]
