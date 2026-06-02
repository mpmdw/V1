"""FastAPI app: upload book photos, get a sourced edition/value judgment."""

from __future__ import annotations

import os
import tempfile
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

from bookscout.config import settings
from bookscout.extraction import extract
from bookscout.extraction.schemas import BookExtraction
from bookscout.models.provider import get_provider
from bookscout.store import (
    get_session,
    init_db,
    list_submissions,
    save_image,
    save_session,
    save_submission,
    store_image,
)
from bookscout.web.resolve import resolve
from bookscout.web.spotting import is_sufficient, merge_with_provenance, spotted_elements
from bookscout.web.synthesize import build_analysis_log, build_response

app = FastAPI(title="BookScout Web Beta")

_STATIC = Path(__file__).parent / "static"

try:
    init_db()
except Exception:  # pragma: no cover - best effort at import time
    pass


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (_STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/api/history")
def history() -> JSONResponse:
    return JSONResponse({"submissions": list_submissions(limit=20)})


@app.post("/api/identify")
async def identify(
    files: list[UploadFile] = File(...),
    session_id: str = Form(default=""),
) -> JSONResponse:
    # Whatever happens, return JSON — never a plain-text 500 the browser can't parse.
    try:
        return await _identify(files, session_id)
    except Exception as e:  # pragma: no cover - last-resort guard
        return JSONResponse(
            {
                "sufficient_evidence": False,
                "spotted_elements": [],
                "identification": {},
                "value_estimate": None,
                "explanation": "Something went wrong while processing the upload.",
                "sources": [],
                "caveats": [f"Server error: {type(e).__name__}: {e}"],
            },
            status_code=200,
        )


async def _identify(files: list[UploadFile], session_id: str) -> JSONResponse:
    # Continue an existing session if one was passed, otherwise start a new one. Photos in a
    # session accumulate, so a follow-up shot (e.g. the copyright page) refines the verdict.
    prior = get_session(session_id) if session_id else None
    if not session_id:
        session_id = uuid.uuid4().hex[:12]
    prior_n = prior["n_images"] if prior else 0
    seed = BookExtraction.model_validate(prior["extraction"]) if prior else None

    extractions: list[BookExtraction] = []
    errors: list[str] = []
    image_records = []  # (ImageRecord) for successfully-read photos, linked after save
    timing_ms: dict[str, float] = {}
    _t_extract = time.perf_counter()

    for f in files:
        data = await f.read()
        suffix = Path(f.filename or "image.jpg").suffix or ".jpg"
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(data)
                tmp_path = tmp.name
            result = extract(tmp_path)
            if result.success and result.extraction is not None:
                extractions.append(result.extraction)
                # Persist the photo bytes (content-addressed; no-op if storage disabled).
                try:
                    rec = store_image(data, suffix, result.extraction.image_type)
                    if rec is not None:
                        image_records.append(rec)
                except Exception:  # pragma: no cover - storage is best-effort
                    pass
            else:
                errors.append(result.error or "extraction failed")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

    new_count = len(extractions)
    total_images = prior_n + new_count

    if not extractions and seed is None:
        payload = {
            "session_id": session_id,
            "sufficient_evidence": False,
            "spotted_elements": [],
            "identification": {},
            "value_estimate": None,
            "explanation": "Could not read any of the uploaded image(s).",
            "sources": [],
            "caveats": errors or ["No images processed."],
            "suggestions": [
                "The copyright page (the back of the title page) — well-lit and in focus.",
                "The title page (full title and author).",
                "Avoid glare and fill the frame with the page so the small print is legible.",
            ],
            "extraction_errors": errors,
        }
        return JSONResponse(payload)

    timing_ms["extract"] = (time.perf_counter() - _t_extract) * 1000

    # Merge the running session extraction (seed) with any new photos, tracking which photo
    # supplied each merged field (provenance) for the analysis log.
    to_merge = ([seed] if seed is not None else []) + extractions
    merged, provenance = merge_with_provenance(to_merge)
    spotted = spotted_elements(merged)
    sufficient = is_sufficient(merged)

    # Persist the running merged state so the next photo builds on it.
    try:
        save_session(session_id, merged.model_dump(), total_images)
    except Exception:  # pragma: no cover - best effort
        pass

    # Resolve cheapest-first (knowledge -> rules -> online). Today only the online path
    # answers, so this is byte-identical to calling run_search directly.
    _t_resolve = time.perf_counter()
    judgment, resolution_path = resolve(merged, spotted) if sufficient else (None, "none")
    timing_ms["resolve"] = (time.perf_counter() - _t_resolve) * 1000

    response = build_response(merged, spotted, sufficient, judgment)
    # Full audit trail: what each photo yielded, field provenance, signals, agent + timing.
    analysis_log = build_analysis_log(
        to_merge,
        provenance,
        merged,
        spotted,
        judgment,
        timing_ms,
        resolution_path,
        model_id=settings.model_id,
        capabilities=get_provider().capabilities.model_dump(),
    )
    response["analysis_log"] = analysis_log
    response["session_id"] = session_id
    response["resolution_path"] = resolution_path  # which path answered (PR-3b analysis_log)
    response["images_analyzed"] = total_images
    response["images_uploaded"] = total_images
    response["images_added"] = new_count
    response["is_followup"] = prior is not None
    if errors:
        response.setdefault("caveats", []).append(f"{len(errors)} new image(s) could not be read.")
    if prior is not None:
        note = f"Updated with {new_count} more photo(s) — {total_images} total for this book."
        response["explanation"] = (note + " " + (response.get("explanation") or "")).strip()

    submission_id = None
    try:
        submission_id = save_submission(response, merged.model_dump(), spotted, total_images)
        response["id"] = submission_id
    except Exception as e:  # pragma: no cover - persistence is best-effort
        response.setdefault("caveats", []).append(f"(Not saved: {e})")

    # Link any stored photos to this submission + session.
    for rec in image_records:
        try:
            save_image(rec, submission_id=submission_id, session_id=session_id)
        except Exception:  # pragma: no cover - best effort
            pass

    return JSONResponse(response)
