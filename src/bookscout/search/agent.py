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


def _judgment_from_json(data: dict[str, Any], raw: str) -> SearchJudgment:
    sources = []
    for s in data.get("sources", []) or []:
        if isinstance(s, dict):
            sources.append(Source(title=s.get("title"), url=s.get("url")))
    return SearchJudgment(
        title=data.get("title"),
        author=data.get("author"),
        publisher=data.get("publisher"),
        year=data.get("year"),
        edition_guess=data.get("edition_guess"),
        printing_guess=data.get("printing_guess"),
        is_first_edition=data.get("is_first_edition"),
        confidence=float(data.get("confidence") or 0.0),
        value_low=data.get("value_low"),
        value_high=data.get("value_high"),
        value_currency=data.get("value_currency") or "USD",
        value_basis=data.get("value_basis"),
        explanation=data.get("explanation") or "",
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

Use web search to:
1. Identify the work (title, author) and this specific edition/printing (publisher, year).
2. Find the issue points that distinguish a TRUE first edition / first printing for THIS \
title and publisher, and judge whether the observed signals match them.
3. ONLY IF you can identify the edition/printing with reasonable confidence, estimate a \
current fair-market value range in USD for a typical-condition copy, and say what it is based \
on (dealer listings, auction records, price guides).

Cite real sources for every claim. Do not invent issue points, values, or URLs. If the \
evidence is thin or contradictory, say so. Write your findings in plain prose."""

_EXTRACT_SYSTEM = """Convert the assistant's book-research notes into a single JSON object. \
Output ONLY the JSON object, starting with {. Use null where the notes are unsure. Schema:
{
  "title": string|null, "author": string|null, "publisher": string|null, "year": int|null,
  "edition_guess": string|null, "printing_guess": string|null,
  "is_first_edition": true|false|null, "confidence": number 0..1,
  "value_low": int|null, "value_high": int|null, "value_currency": "USD",
  "value_basis": string|null, "explanation": string,
  "sources": [ {"title": string, "url": string} ]
}"""


def _anthropic_post(payload: dict, headers: dict):
    import httpx

    return httpx.post(
        "https://api.anthropic.com/v1/messages",
        json=payload,
        headers=headers,
        timeout=settings.request_timeout,
    )


def _run_anthropic(user_prompt: str) -> SearchJudgment:
    """Two-step: (1) research with web search in prose, (2) coerce to strict JSON.

    Asking for tool use *and* strict JSON in one call is unreliable — the model answers in
    prose and ignores the JSON instruction. Splitting the steps makes the final output
    guaranteed-parseable (JSON prefill) while still grounding it in real web research.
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

    # --- Step 2: coerce the prose into strict JSON (no tools, JSON prefill) ---
    extract_payload = {
        "model": settings.anthropic_search_model,
        "max_tokens": settings.search_max_tokens,
        "system": _EXTRACT_SYSTEM,
        "messages": [
            {"role": "user", "content": f"Research notes:\n\n{research_text}"},
            {"role": "assistant", "content": "{"},  # prefill forces a JSON object
        ],
    }
    try:
        resp2 = _anthropic_post(extract_payload, headers)
        body2 = resp2.json()
        text2 = "{" + "".join(
            b.get("text", "") for b in body2.get("content", []) if b.get("type") == "text"
        )
        data = parse_extraction_json(text2)
        judgment = _judgment_from_json(data, research_text)
    except (httpx.HTTPError, KeyError, ValueError, json.JSONDecodeError):
        # Coercion failed — still return the prose findings + citations rather than nothing.
        judgment = SearchJudgment(explanation=research_text, raw_response=research_text)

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
