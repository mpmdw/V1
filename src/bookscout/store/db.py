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

# A session accumulates the merged extraction across several uploads for one book, so
# follow-up photos refine the same verdict instead of starting over.
_SESSION_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id      TEXT PRIMARY KEY,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    n_images        INTEGER NOT NULL,
    extraction_json TEXT
);
"""


def _path(db_path: Path | None) -> Path:
    return db_path or settings.db_path


def init_db(db_path: Path | None = None) -> None:
    """Create the submissions + sessions tables if they do not exist."""
    p = _path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(p) as conn:
        conn.execute(_SCHEMA)
        conn.execute(_SESSION_SCHEMA)


def get_session(session_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    """Return {'n_images', 'extraction'} for a session, or None if unknown."""
    if not session_id:
        return None
    p = _path(db_path)
    init_db(p)
    with sqlite3.connect(p) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT n_images, extraction_json FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
    if not row:
        return None
    return {"n_images": row["n_images"], "extraction": json.loads(row["extraction_json"] or "{}")}


def save_session(
    session_id: str, extraction: dict[str, Any], n_images: int, db_path: Path | None = None
) -> None:
    """Upsert the running merged extraction for a session."""
    p = _path(db_path)
    init_db(p)
    now = datetime.now(UTC).isoformat()
    with sqlite3.connect(p) as conn:
        conn.execute(
            """
            INSERT INTO sessions (session_id, created_at, updated_at, n_images, extraction_json)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                updated_at = excluded.updated_at,
                n_images = excluded.n_images,
                extraction_json = excluded.extraction_json
            """,
            (session_id, now, now, n_images, json.dumps(extraction)),
        )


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
