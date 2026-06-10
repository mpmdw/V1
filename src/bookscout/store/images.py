"""Content-addressed image store.

Saves each uploaded photo to ``<image_dir>/<sha256><suffix>`` so identical uploads dedupe to
one file. This is the durable photo corpus that the knowledge DB (PR-4) and any future local
visual model build on. Storage is gated by ``settings.store_images`` (``BOOKSCOUT_STORE_IMAGES``)
— when off, :func:`store_image` is a no-op returning ``None``.

The DB row for each image lives in ``store/db.py`` (``images`` table); this module owns the
bytes-on-disk side and returns an :class:`ImageRecord` the caller persists via ``save_image``.
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

from pydantic import BaseModel

from bookscout.config import settings

_MIME_BY_SUFFIX = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".heic": "image/heic",
    ".heif": "image/heif",
}


class ImageRecord(BaseModel):
    """A stored image's metadata (mirrors the ``images`` table, minus the FK links)."""

    sha256: str
    stored_path: str
    mime: str
    width: int | None = None
    height: int | None = None
    bytes: int
    image_type: str | None = None


def _dimensions(data: bytes) -> tuple[int | None, int | None]:
    """Return (width, height) using PIL, or (None, None) if unreadable.

    Registers the HEIF opener so iPhone HEIC photos report dimensions too (PIL alone can't
    decode HEIC). Best-effort: any failure yields (None, None).
    """
    try:
        from PIL import Image

        try:  # enable HEIC/HEIF if pillow-heif is installed
            from pillow_heif import register_heif_opener

            register_heif_opener()
        except Exception:
            pass

        with Image.open(io.BytesIO(data)) as im:
            return im.width, im.height
    except Exception:
        return None, None


def store_image(
    data: bytes,
    suffix: str,
    image_type: str | None = None,
    image_dir: Path | None = None,
) -> ImageRecord | None:
    """Persist image bytes content-addressed by sha256; dedupe identical uploads.

    Returns an :class:`ImageRecord`, or ``None`` when storage is disabled
    (``settings.store_images is False``). Re-storing identical bytes does not rewrite the file.
    """
    if not settings.store_images:
        return None

    root = Path(image_dir) if image_dir is not None else settings.image_dir
    root.mkdir(parents=True, exist_ok=True)

    sha = hashlib.sha256(data).hexdigest()
    ext = (suffix or "").lower()
    if ext and not ext.startswith("."):
        ext = "." + ext
    mime = _MIME_BY_SUFFIX.get(ext, "application/octet-stream")

    path = root / f"{sha}{ext}"
    if not path.exists():  # dedupe: identical bytes -> same filename -> write once
        path.write_bytes(data)

    width, height = _dimensions(data)
    return ImageRecord(
        sha256=sha,
        stored_path=str(path),
        mime=mime,
        width=width,
        height=height,
        bytes=len(data),
        image_type=image_type,
    )


def export_manifest(out_path: Path | None = None) -> Path:
    """Write ``images.jsonl`` pairing each stored image with its submission fields + verdict.

    The seed of the publishing-info dataset: one JSON line per image row joined to its
    submission's extraction and final response. Returns the path written.
    """
    import json
    import sqlite3

    from bookscout.store.db import _path  # local import to avoid a cycle at module load

    out = Path(out_path) if out_path is not None else (settings.image_dir / "images.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(_path(None)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT i.sha256, i.stored_path, i.image_type, i.width, i.height,
                   s.extraction_json, s.response_json
            FROM images i LEFT JOIN submissions s ON i.submission_id = s.id
            ORDER BY i.created_at
            """
        ).fetchall()

    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            rec = {
                "sha256": r["sha256"],
                "stored_path": r["stored_path"],
                "image_type": r["image_type"],
                "width": r["width"],
                "height": r["height"],
                "extraction": json.loads(r["extraction_json"]) if r["extraction_json"] else None,
                "verdict": (
                    json.loads(r["response_json"]).get("identification")
                    if r["response_json"]
                    else None
                ),
            }
            f.write(json.dumps(rec) + "\n")
    return out


def gc_orphans(known_sha256: set[str], image_dir: Path | None = None) -> int:
    """Delete stored image files whose sha256 is not in ``known_sha256``; return count removed.

    Helper for pruning files no longer referenced by any DB row. Caller supplies the live set
    (e.g. from ``list_images``); a CLI wrapper is optional/future.
    """
    root = Path(image_dir) if image_dir is not None else settings.image_dir
    if not root.exists():
        return 0
    removed = 0
    for f in root.iterdir():
        if f.is_file() and f.stem not in known_sha256:
            f.unlink()
            removed += 1
    return removed
