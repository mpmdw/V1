"""Verdict stage: synthesize the final verdict."""

from bookscout.verdict.judge import judge
from bookscout.verdict.schemas import ProcessingLog, Verdict

__all__ = ["judge", "Verdict", "ProcessingLog"]
