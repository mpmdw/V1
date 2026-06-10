"""Tests for the SQLite submission store (using a temp DB)."""

from bookscout.store import db


def test_init_save_list(tmp_path):
    p = tmp_path / "test.db"
    db.init_db(p)

    response = {
        "sufficient_evidence": True,
        "identification": {"title": "Dune"},
        "value_estimate": {"low": 1000, "high": 5000},
    }
    rid = db.save_submission(response, {"title": "Dune"}, [{"element": "Title"}], 2, db_path=p)
    assert rid >= 1

    rows = db.list_submissions(db_path=p)
    assert len(rows) == 1
    assert rows[0]["title"] == "Dune"
    assert rows[0]["value_low"] == 1000
    assert rows[0]["n_images"] == 2
    assert rows[0]["sufficient"] == 1


def test_save_submission_persists_analysis_json(tmp_path):
    p = tmp_path / "test.db"
    import json
    import sqlite3

    response = {
        "sufficient_evidence": True,
        "identification": {"title": "Dune"},
        "analysis_log": {"resolution_path": "online", "timing_ms": {"extract": 10}},
    }
    rid = db.save_submission(response, {"title": "Dune"}, [], 1, db_path=p)
    with sqlite3.connect(p) as conn:
        row = conn.execute("SELECT analysis_json FROM submissions WHERE id = ?", (rid,)).fetchone()
    assert row[0] is not None
    assert json.loads(row[0])["resolution_path"] == "online"


def test_list_orders_desc(tmp_path):
    p = tmp_path / "test.db"
    for i in range(3):
        db.save_submission(
            {"sufficient_evidence": True, "identification": {"title": f"B{i}"}},
            {},
            [],
            1,
            db_path=p,
        )
    rows = db.list_submissions(db_path=p)
    assert [r["title"] for r in rows] == ["B2", "B1", "B0"]
