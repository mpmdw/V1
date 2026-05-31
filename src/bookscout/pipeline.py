"""Pipeline: orchestrate Extract -> Match -> Rules -> Verdict, with timing and logging."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from bookscout.config import settings
from bookscout.extraction import extract
from bookscout.matching import match as match_book
from bookscout.rules import evaluate_rules
from bookscout.verdict import ProcessingLog, Verdict, judge


def identify(image_path: Path | str, save_log: bool = True) -> ProcessingLog:
    """Run the full identification pipeline on an image and return a ProcessingLog.

    The verdict is always populated (even on extraction failure) so callers have something
    to render.
    """
    image_path = Path(image_path)
    log_id = uuid.uuid4().hex[:8]
    timing: dict[str, float] = {}

    # --- Extract ---
    t0 = time.perf_counter()
    extraction_result = extract(image_path)
    timing["extract_ms"] = (time.perf_counter() - t0) * 1000

    if not extraction_result.success or extraction_result.extraction is None:
        verdict = Verdict(
            confidence=0.0,
            explanation=f"Extraction failed: {extraction_result.error}",
            warnings=["Extraction failed"],
        )
        log = ProcessingLog(
            log_id=log_id,
            timestamp=datetime.now(UTC).isoformat(),
            image_path=str(image_path),
            model_id=settings.model_id,
            extraction=extraction_result,
            verdict=verdict,
            timing_ms=timing,
        )
        if save_log:
            _save_log(log)
        return log

    extraction = extraction_result.extraction

    # --- Match ---
    t0 = time.perf_counter()
    match_result = match_book(extraction)
    timing["match_ms"] = (time.perf_counter() - t0) * 1000

    # --- Rules ---
    t0 = time.perf_counter()
    rules = evaluate_rules(extraction, match_result.publisher_id, extraction.year)
    timing["rules_ms"] = (time.perf_counter() - t0) * 1000

    # --- Verdict ---
    t0 = time.perf_counter()
    verdict = judge(extraction, match_result, rules)
    timing["verdict_ms"] = (time.perf_counter() - t0) * 1000

    log = ProcessingLog(
        log_id=log_id,
        timestamp=datetime.now(UTC).isoformat(),
        image_path=str(image_path),
        model_id=settings.model_id,
        extraction=extraction_result,
        match=match_result,
        rules=rules,
        verdict=verdict,
        timing_ms=timing,
    )
    if save_log:
        _save_log(log)
    return log


def _save_log(log: ProcessingLog) -> Path:
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    path = settings.logs_dir / f"{log.log_id}.json"
    path.write_text(log.model_dump_json(indent=2), encoding="utf-8")
    return path
