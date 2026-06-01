"""FastAPI app: upload book photos, get a sourced edition/value judgment."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

from bookscout.extraction import extract
from bookscout.search import run_search
from bookscout.store import init_db, list_submissions, save_submission
from bookscout.web.spotting import is_sufficient, merge_extractions, spotted_elements
from bookscout.web.synthesize import build_response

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
async def identify(files: list[UploadFile] = File(...)) -> JSONResponse:
    # Whatever happens, return JSON — never a plain-text 500 the browser can't parse.
    try:
        return await _identify(files)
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


async def _identify(files: list[UploadFile]) -> JSONResponse:
    extractions = []
    errors: list[str] = []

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
            else:
                errors.append(result.error or "extraction failed")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

    if not extractions:
        payload = {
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

    merged = merge_extractions(extractions)
    spotted = spotted_elements(merged)
    sufficient = is_sufficient(merged)

    judgment = run_search(merged, spotted) if sufficient else None

    response = build_response(merged, spotted, sufficient, judgment)
    response["images_analyzed"] = len(extractions)
    response["images_uploaded"] = len(files)
    if errors:
        response.setdefault("caveats", []).append(
            f"{len(errors)} of {len(files)} image(s) could not be read."
        )

    try:
        response["id"] = save_submission(response, merged.model_dump(), spotted, len(files))
    except Exception as e:  # pragma: no cover - persistence is best-effort
        response.setdefault("caveats", []).append(f"(Not saved: {e})")

    return JSONResponse(response)
