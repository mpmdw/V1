"""Schemas for the extraction stage (VLM output)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BookExtraction(BaseModel):
    """Structured fields extracted from a copyright-page image."""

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
    bce_indicators: list[str] = Field(default_factory=list)
    raw_text: str | None = None


class ExtractionResult(BaseModel):
    """Wrapper around an extraction attempt (success or failure)."""

    success: bool
    extraction: BookExtraction | None = None
    error: str | None = None
    raw_response: str | None = None
    extraction_time_ms: float = 0.0
