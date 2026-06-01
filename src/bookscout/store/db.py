"""SQLite persistence for submissions.

Intentionally minimal: one row per identify request, storing the extracted fields, spotted
signals, and final response as JSON text. Swap this module for a hosted DB later without
touching the web layer.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bookscout.config import settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS submissions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT NOT NULL,
    n_images        INTEGER NOT NULL,
    sufficient      INTEGER NOT NULL,
    title           TEXT,
    value_low       INTEGER,
    value_high      INTEGER,
    extraction_json TEXT,
    spotted_json    TEXT,
    response_json   TEXT
);
"""


def _path(db_path: Path | None) -> Path:
    return db_path or settings.db_path


def init_db(db_path: Path | None = None) -> None:
    """Create the submissions table if it does not exist."""
    p = _path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(p) as conn:
        conn.execute(_SCHEMA)


def save_submission(
    response: dict[str, Any],
    extraction: dict[str, Any],
    spotted: list[dict[str, Any]],
    n_images: int,
    db_path: Path | None = None,
) -> int:
    """Persist one submission as text; return its row id."""
    p = _path(db_path)
    init_db(p)
    value = response.get("value_estimate") or {}
    with sqlite3.connect(p) as conn:
        cur = conn.execute(
            """
            INSERT INTO submissions
                (created_at, n_images, sufficient, title, value_low, value_high,
                 extraction_json, spotted_json, response_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now(UTC).isoformat(),
                n_images,
                1 if response.get("sufficient_evidence") else 0,
                (response.get("identification") or {}).get("title"),
                value.get("low"),
                value.get("high"),
                json.dumps(extraction),
                json.dumps(spotted),
                json.dumps(response),
            ),
        )
        return int(cur.lastrowid)


def list_submissions(limit: int = 20, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Return the most recent submissions (summary rows)."""
    p = _path(db_path)
    init_db(p)
    with sqlite3.connect(p) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, created_at, n_images, sufficient, title, value_low, value_high
            FROM submissions ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
