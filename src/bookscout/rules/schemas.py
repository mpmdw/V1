"""Schemas for the rule engine."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class RuleType(StrEnum):
    NUMBER_LINE_STARTS_WITH = "NUMBER_LINE_STARTS_WITH"
    NUMBER_LINE_ABSENT = "NUMBER_LINE_ABSENT"
    REQUIRES_STATEMENT = "REQUIRES_STATEMENT"
    LETTER_CODE = "LETTER_CODE"


class RuleResult(BaseModel):
    """Outcome of evaluating one publisher rule against an extraction."""

    rule_type: RuleType
    rule_description: str
    passed: bool
    evidence: str | None = None
    explanation: str = ""
