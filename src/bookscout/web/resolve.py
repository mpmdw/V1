"""Resolution orchestrator — decide a verdict cheapest-first.

The order is: (1) knowledge DB lookup → (2) deterministic rules → (3) online search. The
first two are **stubs today** (they return ``None``), so every request falls through to the
provider's online ``judge`` and the output is byte-identical to before this layer existed.

As the knowledge DB (PR-4) and rules (future) get filled in, those cheaper paths start
answering on their own — fewer online calls, and the hook a future search-less local provider
relies on. ``resolve`` returns the chosen path so callers (and PR-3b's ``analysis_log``) can
record *how* a verdict was reached.
"""

from __future__ import annotations

from bookscout.extraction.schemas import BookExtraction
from bookscout.models.provider import ModelProvider, get_provider
from bookscout.search.schemas import SearchJudgment

# Resolution paths, cheapest-first. Exposed so callers can record which one answered.
PATH_KNOWLEDGE = "knowledge"
PATH_RULES = "rules"
PATH_ONLINE = "online"


def _knowledge_lookup(merged: BookExtraction) -> SearchJudgment | None:
    """Step 1: reuse a prior confident/confirmed fact. Stub until PR-4 (returns None)."""
    return None


def _rules_resolve(merged: BookExtraction, spotted: list[dict]) -> SearchJudgment | None:
    """Step 2: settle deterministically from publisher/era rules. Stub for now (returns None).

    Reuse candidate when built: the dormant ``rules/engine.py`` + ``data/publishers.json``.
    """
    return None


def resolve(
    merged: BookExtraction,
    spotted: list[dict],
    provider: ModelProvider | None = None,
) -> tuple[SearchJudgment | None, str]:
    """Resolve a judgment cheapest-first; return ``(judgment, resolution_path)``.

    Today only step 3 (online) answers, so ``resolution_path`` is always ``"online"`` and the
    result matches calling ``run_search`` directly.
    """
    provider = provider or get_provider()

    hit = _knowledge_lookup(merged)
    if hit is not None:
        return hit, PATH_KNOWLEDGE

    ruled = _rules_resolve(merged, spotted)
    if ruled is not None:
        return ruled, PATH_RULES

    return provider.judge(merged, spotted), PATH_ONLINE
