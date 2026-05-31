"""Schemas for the verdict stage and processing log."""

from __future__ import annotations

from pydantic import BaseModel, Field

from bookscout.extraction.schemas import ExtractionResult
from bookscout.matching.schemas import MatchResult
from bookscout.rules.schemas import RuleResult


class Verdict(BaseModel):
    """Final identification verdict."""

    book_id: str | None = None
    title: str | None = None
    author: str | None = None
    publisher: str | None = None
    year: int | None = None
    is_first_edition: bool | None = None
    is_first_printing: bool | None = None
    confidence: float = 0.0
    value_range: tuple[int, int] | None = None
    explanation: str = ""
    rules_passed: list[str] = Field(default_factory=list)
    rules_failed: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    in_database: bool = False


class ProcessingLog(BaseModel):
    """Full record of one identify run, persisted to logs/{id}.json."""

    log_id: str
    timestamp: str
    image_path: str
    model_id: str
    extraction: ExtractionResult | None = None
    match: MatchResult | None = None
    rules: list[RuleResult] = Field(default_factory=list)
    verdict: Verdict | None = None
    timing_ms: dict[str, float] = Field(default_factory=dict)
