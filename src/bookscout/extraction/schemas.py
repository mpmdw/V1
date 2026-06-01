"""Schemas for the extraction stage (VLM output)."""

from __future__ import annotations

from pydantic import BaseModel, Field

# Page/photo types we classify. "copyright_page" and "limitation_page" are the only ones
# that carry edition/printing evidence; the rest only identify the work.
IMAGE_TYPES = (
    "cover",
    "title_page",
    "copyright_page",
    "limitation_page",
    "dust_jacket",
    "spine",
    "other",
)

# Image types that actually establish the edition/printing (vs. just identifying the work).
EDITION_EVIDENCE_TYPES = frozenset({"copyright_page", "limitation_page"})


class BookExtraction(BaseModel):
    """Structured fields extracted from a single book photo."""

    image_type: str | None = None  # one of IMAGE_TYPES; what kind of page/photo this is
    title: str | None = None
    author: str | None = None
    publisher: str | None = None
    publisher_location: str | None = None
    year: int | None = None
    edition_statement: str | None = None
    printing_statement: str | None = None
    number_line: str | None = None
    number_line_first_digit: int | None = None
    copyright_year: int | None = None
    price: str | None = None
    limitation_statement: str | None = None  # e.g. "No. 1 of 250", "Signed limited edition"
    bce_indicators: list[str] = Field(default_factory=list)
    # All page types seen across merged photos (so the verdict knows what evidence exists).
    image_types_seen: list[str] = Field(default_factory=list)
    raw_text: str | None = None


class ExtractionResult(BaseModel):
    """Wrapper around an extraction attempt (success or failure)."""

    success: bool
    extraction: BookExtraction | None = None
    error: str | None = None
    raw_response: str | None = None
    extraction_time_ms: float = 0.0
