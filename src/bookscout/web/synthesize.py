"""Synthesize the final API response from extraction + spotted signals + search judgment."""

from __future__ import annotations

from typing import Any

from bookscout.config import settings
from bookscout.extraction.schemas import BookExtraction
from bookscout.search.schemas import SearchJudgment
from bookscout.web.spotting import number_line_signal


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
    }

    # Local, deterministic printing hint from the number line (works even with no web search).
    lowest, indicates_first, note = number_line_signal(ext.number_line, ext.number_line_first_digit)
    if indicates_first is not None:
        resp["identification"]["printing_guess"] = (
            "First printing (number line shows 1)" if indicates_first else "Later printing"
        )

    if not sufficient:
        resp["explanation"] = (
            "Not enough identifiable text in the image(s) to assess this book. "
            "Try a clearer photo of the copyright page (the back of the title page)."
        )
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

    return resp
