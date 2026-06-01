"""Lightweight persistence (SQLite text store) for submissions."""

from bookscout.store.db import init_db, list_submissions, save_submission

__all__ = ["init_db", "save_submission", "list_submissions"]
