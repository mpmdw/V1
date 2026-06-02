"""Deterministic 'spotted elements' computed locally from extracted fields.

These are the things we can assert reliably without a model or the web: what text is on the
page and what a number line implies. The number-line logic uses the MINIMUM value in the
line (a true first printing shows a 1), which correctly handles descending lines like
"10 9 8 ... 2" that a naive first-character check would misread as a first printing.
"""

from __future__ import annotations

import re
from typing import Any

from bookscout.extraction.schemas import EDITION_EVIDENCE_TYPES, BookExtraction

_SCALAR_FIELDS = [
    "title",
    "author",
    "publisher",
    "publisher_location",
    "year",
    "edition_statement",
    "printing_statement",
    "number_line",
    "number_line_first_digit",
    "copyright_year",
    "price",
    "limitation_statement",
]


def merge_with_provenance(
    extractions: list[BookExtraction],
) -> tuple[BookExtraction, dict[str, int]]:
    """Merge per-image extractions (first non-empty wins) AND track field provenance.

    Returns ``(merged, provenance)`` where ``provenance`` maps each merged scalar field to the
    index (in ``extractions``) of the photo that supplied it — so the analysis log can show
    "publisher came from photo 2." Index 0 is the prior-session seed when one was prepended.

    Tracks the set of page types seen across all photos in ``image_types_seen`` so the verdict
    knows what kind of evidence is present (a cover identifies the work; only a
    copyright/limitation page establishes the edition).
    """
    merged = BookExtraction()
    provenance: dict[str, int] = {}
    raw_texts: list[str] = []
    bce: list[str] = []
    types_seen: list[str] = []
    for idx, e in enumerate(extractions):
        if e is None:
            continue
        for field in _SCALAR_FIELDS:
            if getattr(merged, field) in (None, "") and getattr(e, field) not in (None, ""):
                setattr(merged, field, getattr(e, field))
                provenance[field] = idx
        # carry forward any types already accumulated (when merging a prior session seed)
        for t in e.image_types_seen or ([e.image_type] if e.image_type else []):
            if t and t not in types_seen:
                types_seen.append(t)
        if e.raw_text:
            raw_texts.append(e.raw_text)
        bce.extend(e.bce_indicators or [])
    merged.image_types_seen = types_seen
    merged.image_type = types_seen[0] if types_seen else None
    merged.raw_text = "\n\n".join(raw_texts) or None
    merged.bce_indicators = list(dict.fromkeys(bce))
    return merged, provenance


def merge_extractions(extractions: list[BookExtraction]) -> BookExtraction:
    """Merge several per-image extractions into one (first non-empty wins per field).

    Back-compat wrapper around :func:`merge_with_provenance` for callers that don't need the
    provenance map.
    """
    merged, _ = merge_with_provenance(extractions)
    return merged


def has_edition_evidence(ext: BookExtraction) -> bool:
    """True if any photo seen is a copyright/limitation page, OR edition fields were read.

    These are the only grounds for asserting edition/printing. A cover + title alone is not
    enough — it identifies the *work*, not the *edition*.
    """
    if set(ext.image_types_seen or []) & EDITION_EVIDENCE_TYPES:
        return True
    # Fall back to actual signals in case classification missed but the data is present.
    return bool(ext.edition_statement or ext.number_line or ext.limitation_statement)


def number_line_signal(
    number_line: str | None, first_digit: int | None = None
) -> tuple[int | None, bool | None, str]:
    """Return (lowest_value, indicates_first_printing, note) for a number line.

    The reliable rule: a true first printing's number line contains a **1**. Printers drop
    the lowest number with each printing, so a line missing the 1 is a later printing.

    Note: in a number line a standalone ``0`` represents 10 (e.g. "1 2 3 4 5 6 7 8 9 0"),
    so it is never the "lowest" — we normalize 0 -> 10 before taking the minimum.
    """
    nums = [int(x) for x in re.findall(r"\d+", number_line or "")]
    if not nums:
        return None, None, "No number line present."
    if 1 in nums:
        return 1, True, "Number line includes 1 — consistent with a first printing."
    normalized = [10 if n == 0 else n for n in nums]
    lowest = min(normalized)
    return (
        lowest,
        False,
        f"Lowest number in the line is {lowest}, not 1 — indicates a later printing "
        f"(printers remove the lowest number with each printing).",
    )


def spotted_elements(ext: BookExtraction) -> list[dict[str, Any]]:
    """Build the human-facing list of elements we can see on the page(s)."""
    spotted: list[dict[str, Any]] = []

    def add(element: str, value: Any, significance: str = "") -> None:
        spotted.append({"element": element, "value": value, "significance": significance})

    if ext.image_types_seen:
        pretty = ", ".join(t.replace("_", " ") for t in ext.image_types_seen)
        note = (
            "Includes a copyright/limitation page — edition can be assessed."
            if has_edition_evidence(ext)
            else "No copyright page yet — can identify the book but not confirm the edition."
        )
        add("Photos analyzed", pretty, note)
    if ext.title:
        add("Title", ext.title)
    if ext.author:
        add("Author", ext.author)
    if ext.publisher:
        add("Publisher", ext.publisher, "Used to look up that publisher's first-edition practice.")
    if ext.year:
        add("Year on page", ext.year)
    if ext.copyright_year and ext.copyright_year != ext.year:
        add("Copyright year", ext.copyright_year)
    if ext.edition_statement:
        add(
            "Edition statement", ext.edition_statement, "An explicit statement printed on the page."
        )
    if ext.printing_statement:
        add("Printing statement", ext.printing_statement)
    if ext.number_line:
        _, _, note = number_line_signal(ext.number_line, ext.number_line_first_digit)
        add("Number line", ext.number_line, note)
    if ext.price:
        add(
            "Printed price",
            ext.price,
            "Helps date the issue / spot clipped or absent jacket prices.",
        )
    if ext.limitation_statement:
        add(
            "Limitation",
            ext.limitation_statement,
            "A numbered/signed limited issue — often the highest-value point.",
        )
    for ind in ext.bce_indicators or []:
        add("Book-club indicator", ind, "Typically means NOT a first edition.")
    return spotted


def is_sufficient(ext: BookExtraction) -> bool:
    """Whether there is enough identifiable text to attempt a judgment."""
    if any([ext.title, ext.author, ext.publisher, ext.edition_statement, ext.number_line]):
        return True
    return bool(ext.raw_text and len(ext.raw_text.strip()) >= 20)
