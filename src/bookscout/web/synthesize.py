"""Synthesize the final API response from extraction + spotted signals + search judgment."""

from __future__ import annotations

from typing import Any

from bookscout.config import settings
from bookscout.extraction.schemas import BookExtraction
from bookscout.search.schemas import SearchJudgment
from bookscout.web.spotting import _SCALAR_FIELDS, has_edition_evidence, number_line_signal

# Max confidence allowed for an identification made without copyright-page evidence
# (a cover identifies the work, not the edition).
_COVER_CONFIDENCE_CAP = 0.4


def build_analysis_log(
    extractions: list[BookExtraction],
    provenance: dict[str, int],
    merged: BookExtraction,
    spotted: list[dict[str, Any]],
    judgment: SearchJudgment | None,
    timing_ms: dict[str, float],
    resolution_path: str,
    model_id: str,
    capabilities: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the auditable "what it saw / analyzed / used" record (additive to the response).

    Captures, per run: each image (index, type, which fields it yielded), the merged-field
    provenance, the signals computed, the agent prompt size + source count, per-stage timing,
    the model + capabilities, and which resolution path answered.
    """
    images = []
    for idx, e in enumerate(extractions):
        if e is None:
            continue
        fields_found = [f for f in _SCALAR_FIELDS if getattr(e, f, None) not in (None, "")]
        images.append({"index": idx, "image_type": e.image_type, "fields_found": fields_found})

    sources = judgment.sources if judgment else []
    return {
        "images": images,
        "field_provenance": provenance,  # merged field -> source image index
        "signals": spotted,  # the deterministic "spotted elements"
        "agent": {
            "model_id": model_id,
            "capabilities": capabilities or {},
            "n_sources": len(sources),
            "explanation_chars": len(judgment.explanation) if judgment else 0,
            "error": judgment.error if judgment else None,
        },
        "resolution_path": resolution_path,
        "timing_ms": {k: round(v, 1) for k, v in timing_ms.items()},
    }


def _photo_suggestions(ext: BookExtraction) -> list[str]:
    """Targeted 'photograph this next' guidance based on what's missing from the extraction."""
    tips: list[str] = []
    # The copyright page is the single most important missing piece — lead with it.
    if not has_edition_evidence(ext):
        tips.append(
            "The COPYRIGHT PAGE (back of the title page) — this is what confirms the edition: "
            "the 'First Edition' line, the number line, and the publisher imprint."
        )
        tips.append(
            "Any LIMITATION page (e.g. 'No. 1 of 250' or a signed/limited statement) — this "
            "strongly affects identity and value."
        )
    if not ext.title or not ext.author:
        tips.append("The title page (the page with the full title and author).")
    if not ext.edition_statement and not ext.number_line and has_edition_evidence(ext):
        tips.append(
            "A closer, well-lit shot of the copyright page showing the 'First Edition' line "
            "and number line (the row of digits like '1 2 3 4 5 6 7 8 9')."
        )
    if not ext.price:
        tips.append(
            "The dust-jacket front flap (top corner), which usually shows the original price."
        )
    if not tips:
        tips.append(
            "A sharper, glare-free photo of the copyright page, or the dust-jacket flap, "
            "may help confirm the edition."
        )
    return tips


def build_response(
    ext: BookExtraction,
    spotted: list[dict[str, Any]],
    sufficient: bool,
    judgment: SearchJudgment | None,
) -> dict[str, Any]:
    """Assemble the JSON contract returned to the browser.

    Value is only included when the search agent reached at least
    ``value_confidence_threshold`` confidence — otherwise it is withheld with a caveat.
    """
    resp: dict[str, Any] = {
        "sufficient_evidence": sufficient,
        "spotted_elements": spotted,
        "identification": {
            "title": ext.title,
            "author": ext.author,
            "publisher": ext.publisher,
            "year": ext.year,
            "edition_guess": None,
            "printing_guess": None,
            "is_first_edition": None,
            "confidence": 0.0,
        },
        "value_estimate": None,
        "explanation": "",
        "sources": [],
        "caveats": [],
        "suggestions": [],
    }

    # Local, deterministic printing hint from the number line (works even with no web search).
    lowest, indicates_first, note = number_line_signal(ext.number_line, ext.number_line_first_digit)
    if indicates_first is not None:
        resp["identification"]["printing_guess"] = (
            "First printing (number line shows 1)" if indicates_first else "Later printing"
        )

    if not sufficient:
        resp["explanation"] = "Not enough identifiable text in the image(s) to assess this book."
        resp["suggestions"] = _photo_suggestions(ext)
        return resp

    if judgment is None or judgment.error:
        # We have signals but couldn't run web research — report what we can, locally.
        resp["explanation"] = (
            "Reporting the elements visible on the page. Web research was not available"
            + (f" ({judgment.error})" if judgment and judgment.error else "")
            + "."
        )
        if note:
            resp["caveats"].append(note)
        resp["caveats"].append("Edition/value not confirmed without web research.")
        resp["suggestions"] = _photo_suggestions(ext)
        return resp

    ident = resp["identification"]
    ident["title"] = judgment.title or ext.title
    ident["author"] = judgment.author or ext.author
    ident["publisher"] = judgment.publisher or ext.publisher
    ident["year"] = judgment.year or ext.year
    ident["edition_guess"] = judgment.edition_guess
    ident["printing_guess"] = judgment.printing_guess or ident["printing_guess"]
    ident["is_first_edition"] = judgment.is_first_edition
    ident["confidence"] = judgment.confidence

    resp["explanation"] = judgment.explanation
    resp["sources"] = [s.model_dump() for s in judgment.sources]

    # --- Evidence gating (belt-and-suspenders) ---
    # Without a copyright/limitation page we can identify the WORK but not the EDITION. Enforce
    # this in code regardless of what the model returned: void any first-edition claim and cap
    # confidence, so a cover-only upload can't read as a confident edition verdict.
    if not has_edition_evidence(ext):
        ident["is_first_edition"] = None
        ident["edition_guess"] = None
        ident["printing_guess"] = None
        ident["confidence"] = min(ident["confidence"] or 0.0, _COVER_CONFIDENCE_CAP)
        resp["value_estimate"] = None
        resp["caveats"].append(
            "No copyright page seen — the book is identified, but the edition/printing and "
            "value can't be confirmed from this alone."
        )
        resp["explanation"] = (
            (judgment.explanation or "").strip()
            + " Add a photo of the copyright page (and any limitation page) to confirm the "
            "edition."
        ).strip()
        resp["suggestions"] = _photo_suggestions(ext)
        return resp

    if (
        judgment.confidence >= settings.value_confidence_threshold
        and judgment.value_low is not None
        and judgment.value_high is not None
    ):
        resp["value_estimate"] = {
            "low": judgment.value_low,
            "high": judgment.value_high,
            "currency": judgment.value_currency,
            "basis": judgment.value_basis,
        }
    elif judgment.value_low is not None:
        resp["caveats"].append(
            f"A value was found but confidence ({judgment.confidence:.0%}) is below the "
            f"{settings.value_confidence_threshold:.0%} threshold, so it is withheld."
        )

    # If the edition couldn't be pinned down or confidence is low, suggest what to photograph.
    if (
        judgment.is_first_edition is None
        or judgment.confidence < settings.value_confidence_threshold
    ):
        resp["suggestions"] = _photo_suggestions(ext)

    return resp
