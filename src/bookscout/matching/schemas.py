"""Schemas for the matching stage."""

from __future__ import annotations

from pydantic import BaseModel


class MatchResult(BaseModel):
    """Result of matching an extraction to the reference database."""

    matched: bool
    book_id: str | None = None
    publisher_id: str | None = None
    confidence: float = 0.0
    match_details: str = ""
