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


# One row per stored image, content-addressed by sha256 and linked to its submission/session.
_IMAGES_SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
    sha256        TEXT PRIMARY KEY,
    stored_path   TEXT NOT NULL,
    mime          TEXT,
    width         INTEGER,
    height        INTEGER,
    bytes         INTEGER,
    submission_id INTEGER,
    session_id    TEXT,
    image_type    TEXT,
    created_at    TEXT NOT NULL
);
"""


def _path(db_path: Path | None) -> Path:
    return db_path or settings.db_path


def init_db(db_path: Path | None = None) -> None:
    """Create the submissions + sessions + images tables if they do not exist."""
    p = _path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(p) as conn:
        conn.execute(_SCHEMA)
        conn.execute(_SESSION_SCHEMA)
        conn.execute(_IMAGES_SCHEMA)
        # Additive migration: analysis_log audit blob on existing submissions tables.
        try:
            conn.execute("ALTER TABLE submissions ADD COLUMN analysis_json TEXT")
        except sqlite3.OperationalError:
            pass  # column already exists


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
                 extraction_json, spotted_json, response_json, analysis_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                json.dumps(response.get("analysis_log")) if response.get("analysis_log") else None,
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


def save_image(
    record: Any,
    submission_id: int | None = None,
    session_id: str | None = None,
    db_path: Path | None = None,
) -> str:
    """Upsert one image row (content-addressed by sha256); return its sha256.

    ``record`` is an :class:`bookscout.store.images.ImageRecord` (duck-typed to avoid a circular
    import). Re-storing the same image updates its submission/session links rather than
    duplicating the row.
    """
    p = _path(db_path)
    init_db(p)
    with sqlite3.connect(p) as conn:
        conn.execute(
            """
            INSERT INTO images
                (sha256, stored_path, mime, width, height, bytes,
                 submission_id, session_id, image_type, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(sha256) DO UPDATE SET
                submission_id = COALESCE(excluded.submission_id, images.submission_id),
                session_id = COALESCE(excluded.session_id, images.session_id),
                image_type = COALESCE(excluded.image_type, images.image_type)
            """,
            (
                record.sha256,
                record.stored_path,
                record.mime,
                record.width,
                record.height,
                record.bytes,
                submission_id,
                session_id,
                record.image_type,
                datetime.now(UTC).isoformat(),
            ),
        )
        return str(record.sha256)


def list_images(limit: int = 50, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Return recent image rows (most recent first)."""
    p = _path(db_path)
    init_db(p)
    with sqlite3.connect(p) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT sha256, stored_path, mime, width, height, bytes,
                   submission_id, session_id, image_type, created_at
            FROM images ORDER BY created_at DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
