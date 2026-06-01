"""Schemas for the web-search judgment stage."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Source(BaseModel):
    """A cited web source backing the judgment."""

    title: str | None = None
    url: str | None = None


class SearchJudgment(BaseModel):
    """Result of the search agent interpreting the spotted signals.

    On failure (no API key, network/parse error) ``error`` is set and the rest is empty —
    callers should degrade gracefully rather than treat this as a confident "unknown".
    """

    title: str | None = None
    author: str | None = None
    publisher: str | None = None
    year: int | None = None
    edition_guess: str | None = None
    printing_guess: str | None = None
    is_first_edition: bool | None = None
    confidence: float = 0.0
    value_low: int | None = None
    value_high: int | None = None
    value_currency: str = "USD"
    value_basis: str | None = None
    explanation: str = ""
    sources: list[Source] = Field(default_factory=list)
    raw_response: str | None = None
    error: str | None = None
    debug: str | None = None
