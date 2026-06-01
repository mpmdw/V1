"""Extractor: copyright-page image -> structured BookExtraction via the VLM."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from bookscout.extraction.prompts import EXTRACTION_PROMPT
from bookscout.extraction.schemas import BookExtraction, ExtractionResult
from bookscout.models import VLMError, get_vlm_client

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def parse_extraction_json(text: str) -> dict[str, Any]:
    """Best-effort extraction of a JSON object from a model response.

    Handles raw JSON, ```json fenced blocks, and JSON embedded in surrounding prose.
    Raises ValueError if no JSON object can be parsed.
    """
    if not text or not text.strip():
        raise ValueError("empty model response")

    candidate = text.strip()

    # 1. fenced ```json ... ``` block
    fence = _FENCE_RE.search(candidate)
    if fence:
        candidate = fence.group(1).strip()

    # 2. try as-is
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    # 3. fall back to the first {...} span
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start != -1 and end != -1 and end > start:
        snippet = candidate[start : end + 1]
        return json.loads(snippet)  # may raise JSONDecodeError -> caller wraps

    raise ValueError("no JSON object found in model response")


def _coerce(raw: dict[str, Any]) -> BookExtraction:
    """Build a BookExtraction, parsing number_line_first_digit from number_line if needed."""
    if raw.get("number_line_first_digit") is None and raw.get("number_line"):
        m = re.search(r"\d", str(raw["number_line"]))
        if m:
            raw["number_line_first_digit"] = int(m.group())
    ext = BookExtraction.model_validate(raw)
    # Seed image_types_seen from this single photo's classification so a lone extraction
    # already carries its evidence type before any merge.
    if ext.image_type and not ext.image_types_seen:
        ext.image_types_seen = [ext.image_type]
    return ext


def extract(image_path: Path | str) -> ExtractionResult:
    """Run extraction on an image. Never raises for expected failures — returns a Result."""
    image_path = Path(image_path)
    start = time.perf_counter()
    raw_response: str | None = None
    try:
        result = get_vlm_client().generate(image_path, EXTRACTION_PROMPT)
        raw_response = result.text
        data = parse_extraction_json(raw_response)
        extraction = _coerce(data)
        elapsed = (time.perf_counter() - start) * 1000
        return ExtractionResult(
            success=True,
            extraction=extraction,
            raw_response=raw_response,
            extraction_time_ms=elapsed,
        )
    except (VLMError, FileNotFoundError) as e:
        elapsed = (time.perf_counter() - start) * 1000
        return ExtractionResult(
            success=False, error=str(e), raw_response=raw_response, extraction_time_ms=elapsed
        )
    except (ValueError, json.JSONDecodeError, ValidationError) as e:
        elapsed = (time.perf_counter() - start) * 1000
        return ExtractionResult(
            success=False,
            error=f"Failed to parse model output: {e}",
            raw_response=raw_response,
            extraction_time_ms=elapsed,
        )
    except Exception as e:  # e.g. an undecodable image — never let one file crash the request
        elapsed = (time.perf_counter() - start) * 1000
        return ExtractionResult(
            success=False,
            error=f"Could not process image: {e}",
            raw_response=raw_response,
            extraction_time_ms=elapsed,
        )
