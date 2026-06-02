"""Tests for the content-addressed image store (PR-3a)."""

import hashlib
import io

from PIL import Image

from bookscout.config import settings
from bookscout.store import db, images


def _png_bytes(color="white", size=(40, 50)):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, format="PNG")
    return b.getvalue()


def test_store_image_roundtrip_writes_file_and_record(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "store_images", True)
    monkeypatch.setattr(settings, "image_dir", tmp_path / "imgs")
    data = _png_bytes()

    rec = images.store_image(data, ".png", image_type="cover")
    assert rec is not None
    assert rec.sha256 == hashlib.sha256(data).hexdigest()
    assert rec.mime == "image/png"
    assert rec.bytes == len(data)
    assert rec.width == 40 and rec.height == 50
    assert rec.image_type == "cover"
    # File physically written, named by sha256.
    from pathlib import Path

    assert Path(rec.stored_path).exists()
    assert Path(rec.stored_path).name == f"{rec.sha256}.png"


def test_store_image_identical_bytes_dedupe_single_file(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "store_images", True)
    monkeypatch.setattr(settings, "image_dir", tmp_path / "imgs")
    data = _png_bytes()

    r1 = images.store_image(data, ".png")
    r2 = images.store_image(data, ".png")  # same bytes again
    assert r1.sha256 == r2.sha256
    # Only one file on disk.
    files = list((tmp_path / "imgs").iterdir())
    assert len(files) == 1


def test_store_image_disabled_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "store_images", False)
    monkeypatch.setattr(settings, "image_dir", tmp_path / "imgs")
    rec = images.store_image(_png_bytes(), ".png")
    assert rec is None
    assert not (tmp_path / "imgs").exists()


def test_save_image_links_submission_and_session(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "store_images", True)
    monkeypatch.setattr(settings, "image_dir", tmp_path / "imgs")
    dbp = tmp_path / "s.db"
    rec = images.store_image(_png_bytes(), ".png", image_type="copyright_page")

    db.save_image(rec, submission_id=7, session_id="sess1", db_path=dbp)
    rows = db.list_images(db_path=dbp)
    assert len(rows) == 1
    assert rows[0]["sha256"] == rec.sha256
    assert rows[0]["submission_id"] == 7
    assert rows[0]["session_id"] == "sess1"
    assert rows[0]["image_type"] == "copyright_page"


def test_save_image_upsert_does_not_duplicate_row(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "store_images", True)
    monkeypatch.setattr(settings, "image_dir", tmp_path / "imgs")
    dbp = tmp_path / "s.db"
    rec = images.store_image(_png_bytes(), ".png")
    db.save_image(rec, submission_id=1, session_id="a", db_path=dbp)
    db.save_image(rec, submission_id=2, session_id="b", db_path=dbp)  # same sha256
    rows = db.list_images(db_path=dbp)
    assert len(rows) == 1  # one row, updated in place


def test_gc_orphans_removes_unreferenced_files(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "store_images", True)
    monkeypatch.setattr(settings, "image_dir", tmp_path / "imgs")
    keep = images.store_image(_png_bytes("white"), ".png")
    images.store_image(_png_bytes("black"), ".png")  # will be orphaned
    removed = images.gc_orphans(known_sha256={keep.sha256})
    assert removed == 1
    names = {p.stem for p in (tmp_path / "imgs").iterdir()}
    assert names == {keep.sha256}
