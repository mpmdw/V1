"""Search agent: turn extracted signals into a sourced edition/value judgment via web search.

Two providers:
- "openrouter" (default): reuses OPENROUTER_API_KEY, enables web search by appending ":online"
  to the configured model slug.
- "anthropic": native Claude with the server-side web_search tool (needs ANTHROPIC_API_KEY).

Both return a :class:`SearchJudgment`. Expected failures (missing key, network, bad JSON)
are returned as ``SearchJudgment(error=...)`` rather than raised.
"""

from __future__ import annotations

import json
import re
from typing import Any

from bookscout.config import settings
from bookscout.extraction.extractor import parse_extraction_json
from bookscout.extraction.schemas import BookExtraction
from bookscout.search.schemas import SearchJudgment, Source

SYSTEM_PROMPT = """You are a rare-book identification assistant. You receive fields extracted \
from photographs of a single book (usually its copyright page and title page), plus \
deterministic signals already computed from those fields.

Use web search to:
1. Identify the work (title, author) and this specific edition/printing (publisher, year).
2. Find the issue points that distinguish a TRUE first edition / first printing for THIS \
title and publisher, and judge whether the observed signals match them.
3. ONLY IF you can identify the edition/printing with reasonable confidence, estimate a \
current fair-market value range in USD for a copy in typical condition, and say what that \
figure is based on (dealer listings, auction records, price guides).

Rules:
- Cite real sources (URLs) for your claims. Do not invent issue points, values, or URLs.
- If the evidence is thin or contradictory, say so and lower your confidence. It is correct \
to return null edition/value when you cannot tell.
- Return ONLY a JSON object, no markdown fences, no commentary, matching this schema:
{
  "title": string|null, "author": string|null, "publisher": string|null, "year": int|null,
  "edition_guess": string|null, "printing_guess": string|null,
  "is_first_edition": true|false|null, "confidence": number 0..1,
  "value_low": int|null, "value_high": int|null, "value_currency": "USD",
  "value_basis": string|null, "explanation": string,
  "sources": [ {"title": string, "url": string} ]
}"""


def _build_user_prompt(extraction: BookExtraction, spotted: list[dict[str, Any]]) -> str:
    fields = extraction.model_dump()
    lines = ["Extracted fields:"]
    for k, v in fields.items():
        if k == "raw_text":
            continue
        if v not in (None, "", []):
            lines.append(f"  - {k}: {v}")
    if spotted:
        lines.append("\nDeterministic signals already computed:")
        for s in spotted:
            note = s.get("significance") or ""
            lines.append(f"  - {s.get('element')}: {s.get('value')} ({note})")
    if extraction.raw_text:
        lines.append("\nFull text read from the page(s):")
        lines.append(extraction.raw_text[:2000])
    lines.append(
        "\nIdentify the edition/printing and (only if confident) its value. Return JSON only."
    )
    return "\n".join(lines)


def _parse_confidence(val: Any) -> float:
    """Accept a 0..1 number, a 0..100 number, or a word ('high'/'medium'/'low')."""
    if isinstance(val, (int, float)):
        f = float(val)
        return f / 100.0 if f > 1.0 else f
    if isinstance(val, str):
        words = {"high": 0.85, "medium": 0.6, "moderate": 0.6, "low": 0.3}
        if val.strip().lower() in words:
            return words[val.strip().lower()]
        try:
            f = float(val)
            return f / 100.0 if f > 1.0 else f
        except ValueError:
            return 0.0
    return 0.0


def _as_int(val: Any) -> int | None:
    """Coerce a possibly-stringy number (e.g. '$1,200') to int, or None."""
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return int(val)
    if isinstance(val, str):
        digits = re.sub(r"[^\d]", "", val)
        return int(digits) if digits else None
    return None


def _judgment_from_json(data: dict[str, Any], raw: str) -> SearchJudgment:
    sources = []
    for s in data.get("sources", []) or []:
        if isinstance(s, dict):
            sources.append(Source(title=s.get("title"), url=s.get("url")))
    explanation = (data.get("explanation") or "").strip()
    if len(explanation) > 400:  # safety net; the prompt asks for one short sentence
        explanation = explanation[:397].rstrip() + "…"
    return SearchJudgment(
        title=data.get("title"),
        author=data.get("author"),
        publisher=data.get("publisher"),
        year=_as_int(data.get("year")),
        edition_guess=data.get("edition_guess"),
        printing_guess=data.get("printing_guess"),
        is_first_edition=data.get("is_first_edition")
        if isinstance(data.get("is_first_edition"), bool)
        else None,
        confidence=_parse_confidence(data.get("confidence")),
        value_low=_as_int(data.get("value_low")),
        value_high=_as_int(data.get("value_high")),
        value_currency=data.get("value_currency") or "USD",
        value_basis=data.get("value_basis"),
        explanation=explanation,
        sources=sources,
        raw_response=raw,
    )


def _run_openrouter(user_prompt: str) -> SearchJudgment:
    import httpx

    if not settings.openrouter_api_key:
        return SearchJudgment(error="OPENROUTER_API_KEY not set for the search agent.")

    model = settings.search_model
    if not model.endswith(":online"):
        model = f"{model}:online"  # OpenRouter web-search plugin

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": settings.search_max_tokens,
        "temperature": 0.2,
    }
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/bookscout/bookscout",
        "X-Title": "BookScout",
    }
    url = f"{settings.openrouter_base_url.rstrip('/')}/chat/completions"
    try:
        resp = httpx.post(url, json=payload, headers=headers, timeout=settings.request_timeout)
    except httpx.HTTPError as e:
        return SearchJudgment(error=f"Search request failed: {e}")
    if resp.status_code != 200:
        return SearchJudgment(error=f"Search API HTTP {resp.status_code}: {resp.text[:300]}")
    try:
        content = resp.json()["choices"][0]["message"]["content"]
        data = parse_extraction_json(content)
        return _judgment_from_json(data, content)
    except (KeyError, IndexError, ValueError, json.JSONDecodeError) as e:
        return SearchJudgment(
            error=f"Could not parse search response: {e}", raw_response=resp.text[:500]
        )


_RESEARCH_SYSTEM = """You are a rare-book identification assistant. You receive fields \
extracted from photographs of a single book, plus deterministic signals computed from them.

Use web search to determine, for THIS specific copy:
1. The work and edition/printing (publisher, year, first edition? first printing?).
2. Whether the observed signals match the known issue points for a true first printing.
3. A current fair-market value range in USD (only if you can identify the edition with \
reasonable confidence), and what it is based on.

Be CONCISE: a few short sentences of findings. Cite real sources; do not invent issue \
points, values, or URLs. Do NOT output a JSON object — just brief prose findings."""

_EXTRACT_SYSTEM = """Convert the research notes into a call to the record_book_judgment tool. \
Keep "explanation" to ONE short sentence (<=200 chars). Use null when the notes are unsure."""

# Schema for the forced structured-output tool. The API validates the model's output
# against this, so the result is guaranteed-shaped — no fragile text parsing.
_JUDGMENT_TOOL = {
    "name": "record_book_judgment",
    "description": "Record the edition/printing identification and value estimate.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {"type": ["string", "null"]},
            "author": {"type": ["string", "null"]},
            "publisher": {"type": ["string", "null"]},
            "year": {"type": ["integer", "null"]},
            "edition_guess": {"type": ["string", "null"]},
            "printing_guess": {"type": ["string", "null"]},
            "is_first_edition": {"type": ["boolean", "null"]},
            "confidence": {
                "type": "number",
                "description": "0..1. HIGH=0.85, MEDIUM=0.6, LOW=0.3.",
            },
            "value_low": {"type": ["integer", "null"], "description": "USD, no $ or commas"},
            "value_high": {"type": ["integer", "null"], "description": "USD, no $ or commas"},
            "value_basis": {"type": ["string", "null"]},
            "explanation": {"type": "string", "description": "ONE short sentence."},
        },
        "required": ["confidence", "explanation"],
    },
}


def _anthropic_post(payload: dict, headers: dict):
    import httpx

    return httpx.post(
        "https://api.anthropic.com/v1/messages",
        json=payload,
        headers=headers,
        timeout=settings.request_timeout,
    )


def _run_anthropic(user_prompt: str) -> SearchJudgment:
    """Two-step: (1) research with web search, (2) force a structured tool call.

    Step 2 uses Anthropic's forced ``tool_choice`` so the model must return a JSON object
    validated against ``_JUDGMENT_TOOL`` server-side — the result is guaranteed-shaped, so
    it can never fall through to dumping the raw research prose.
    """
    import httpx

    if not settings.anthropic_api_key:
        return SearchJudgment(error="ANTHROPIC_API_KEY not set for the search agent.")

    headers = {
        "x-api-key": settings.anthropic_api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    # --- Step 1: research (web search, free-form prose) ---
    research_payload = {
        "model": settings.anthropic_search_model,
        "max_tokens": settings.search_max_tokens,
        "system": _RESEARCH_SYSTEM,
        "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}],
        "messages": [{"role": "user", "content": user_prompt}],
    }
    try:
        resp = _anthropic_post(research_payload, headers)
    except httpx.HTTPError as e:
        return SearchJudgment(error=f"Search request failed: {e}")
    if resp.status_code != 200:
        return SearchJudgment(error=f"Search API HTTP {resp.status_code}: {resp.text[:300]}")

    try:
        body = resp.json()
    except ValueError as e:
        return SearchJudgment(error=f"Search returned non-JSON envelope: {e}")

    research_text_parts: list[str] = []
    cited: list[Source] = []
    for block in body.get("content", []):
        if block.get("type") == "text":
            research_text_parts.append(block.get("text", ""))
            for c in block.get("citations", []) or []:
                if c.get("url"):
                    cited.append(Source(title=c.get("title"), url=c.get("url")))
    research_text = "".join(research_text_parts).strip()

    if not research_text:
        return SearchJudgment(error="Search agent returned no usable findings.")

    # --- Step 2: forced structured output via a tool call ---
    extract_payload = {
        "model": settings.anthropic_search_model,
        "max_tokens": 1024,
        "system": _EXTRACT_SYSTEM,
        "tools": [_JUDGMENT_TOOL],
        "tool_choice": {"type": "tool", "name": "record_book_judgment"},
        "messages": [{"role": "user", "content": f"Research notes:\n\n{research_text}"}],
    }
    try:
        resp2 = _anthropic_post(extract_payload, headers)
        if resp2.status_code != 200:
            raise ValueError(f"HTTP {resp2.status_code}: {resp2.text[:200]}")
        body2 = resp2.json()
        tool_input = next(
            (b.get("input", {}) for b in body2.get("content", []) if b.get("type") == "tool_use"),
            None,
        )
        if tool_input is None:
            raise ValueError("no tool_use block in response")
        judgment = _judgment_from_json(tool_input, research_text)
    except (httpx.HTTPError, KeyError, ValueError) as e:
        # Last-resort fallback: a short prose summary + a debug note (should be rare now).
        summary = " ".join(re.split(r"(?<=[.!?])\s+", research_text)[:2]).strip()
        if len(summary) > 400:
            summary = summary[:397].rstrip() + "…"
        judgment = SearchJudgment(
            explanation=summary, raw_response=research_text, debug=f"structured step failed: {e}"
        )

    if not judgment.sources and cited:
        judgment.sources = cited
    return judgment


def run_search(extraction: BookExtraction, spotted: list[dict[str, Any]]) -> SearchJudgment:
    """Run the configured search agent over the extracted signals."""
    user_prompt = _build_user_prompt(extraction, spotted)
    provider = settings.search_provider.lower()
    if provider == "anthropic":
        return _run_anthropic(user_prompt)
    if provider == "openrouter":
        return _run_openrouter(user_prompt)
    return SearchJudgment(error=f"Unknown search_provider '{settings.search_provider}'.")
