"""Web-search agent: interpret extracted signals into a sourced edition/value judgment."""

from bookscout.search.agent import run_search
from bookscout.search.schemas import SearchJudgment, Source

__all__ = ["run_search", "SearchJudgment", "Source"]
