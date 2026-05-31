"""Matching stage: extraction -> reference book."""

from bookscout.matching.matcher import match
from bookscout.matching.schemas import MatchResult

__all__ = ["match", "MatchResult"]
