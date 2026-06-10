# CLAUDE.md

> Project context and guidelines for Claude Code

## Project: BookScout

A **web app** that identifies rare book first editions from photos of a book.

```
upload photo(s) → Claude vision reads the page(s) → merge across photos/session →
Claude web-search agent judges edition/printing + value → sourced, confidence-scored
verdict, persisted to SQLite
```

**Why this approach:** First-edition identification turns on per-publisher, per-era issue
points. We extract structured fields from the photos, compute deterministic "spotted elements"
(number lines, edition statements, limitation pages), and let a web-search agent research the
specific edition and value — returning a confidence-scored, *sourced* verdict rather than an
unexplained guess. Evidence is gated: a cover identifies the *work*; only a copyright/limitation
page establishes the *edition*. Long-term, online search bootstraps a knowledge DB + publisher
rules that resolve most books locally (see the roadmap's north stars).

> **Note:** an earlier CLI/MLX/Qwen proof-of-concept (offline `extract → match → rules →
> verdict`) still lives in the tree (`cli.py`, `pipeline.py`, `matching/`, `rules/`, `verdict/`)
> but is **dormant** — not wired into the web flow. New work targets the web app. The rules
> engine returns to the live path in roadmap Phase 3 (PR D-2).

---

## Key Documents

| Document | Read When |
|----------|-----------|
| `ROADMAP.md` | **Start here, always.** Direction, locked decisions, functionality-preservation invariants (§4), the **status table** (§8 — only status source), decision log (§9), and the phase index (§6). |
| `docs/plans/README.md` | **When told "work on Phase N" or "work on feature X".** The execution protocol: PR loop, checkpoints, validation, mandatory reflection, worklogs, abort rules. |
| `docs/plans/PHASE-*.md` | The per-PR execution specs (work breakdowns, runbooks, acceptance criteria) for the phase you're working. |
| `docs/plans/FEATURES.md` | Feature catalog: shipped / planned (PR ids) / backlog (`B-#`) / rejected. |
| `WEB_BETA.md` | Run/setup notes for the web app. |
| `docs/archive/README.md` | Index of superseded plans (old visions, the CLI POC spec). Historical context only — **never build from these.** |

Work one PR at a time: check ROADMAP §8 for the next PR, open its phase doc, follow the
execution loop in `docs/plans/README.md`. If you make a judgment call the plan didn't
dictate, append a dated entry to the roadmap's Decision log (§9) in the same PR.

---

## Tech Stack (live web path)

| What | Use |
|------|-----|
| Python | 3.11+ |
| Web | FastAPI + uvicorn (`bookscout-web`) |
| HTTP client | httpx |
| Config | pydantic-settings |
| Data models | pydantic v2 |
| Images | Pillow + pillow-heif (iPhone HEIC) |
| Model (vision + search) | Anthropic Claude via the Messages API (`web_search` tool) |
| Persistence | SQLite (`store/db.py`, JSON-text columns) |
| Testing | pytest |
| Linting / formatting | ruff (line-length 100) |

`typer`/`rich`/`thefuzz` and the optional `local`/`mlx` extras belong to the **dormant CLI
path**, not the web app.

---

## Project Structure

```
V1/
├── CLAUDE.md              ← You are here
├── ROADMAP.md             ← Start here: settled plan + phased PRs + decision log
├── README.md
├── WEB_BETA.md            ← Run notes
├── pyproject.toml
├── Makefile
│
├── docs/
│   ├── plans/             ← Execution specs: README (protocol), PHASE-1..5, FEATURES.md
│   ├── archive/           ← Superseded specs (banners explain status). Don't build from.
│   └── metrics/           ← Eval baselines/reports (from roadmap Phase 2 on)
│
├── src/bookscout/
│   ├── config.py          # Settings (pydantic-settings)
│   │
│   ├── web/               # The live app
│   │   ├── app.py         # FastAPI: /api/identify, /api/history, / (upload UI)
│   │   ├── server.py      # `bookscout-web` entry point
│   │   ├── resolve.py     # cheapest-first: knowledge → rules → online (1–2 are stubs)
│   │   ├── spotting.py    # merge_with_provenance, spotted_elements, number_line_signal, gating
│   │   ├── synthesize.py  # build_response + build_analysis_log: evidence/value gating
│   │   └── static/index.html
│   │
│   ├── extraction/        # image -> BookExtraction
│   │   ├── extractor.py   # extract(image_path)
│   │   ├── prompts.py
│   │   └── schemas.py     # BookExtraction, ExtractionResult
│   │
│   ├── search/            # web-search judgment
│   │   ├── agent.py       # run_search(extraction, spotted) -> SearchJudgment
│   │   └── schemas.py     # SearchJudgment, Source
│   │
│   ├── models/            # the swappable provider seam
│   │   ├── provider.py    # ModelProvider Protocol, AnthropicProvider, get_provider()
│   │   └── vlm_client.py  # vision backends: anthropic|openrouter|transformers
│   │
│   ├── store/             # SQLite persistence
│   │   ├── db.py          # submissions + sessions + images tables
│   │   └── images.py      # content-addressed photo store (sha256)
│   │
│   ├── data/loader.py     # reference-data loaders (publishers.json — Phase 3 reuse)
│   │
│   └── (dormant CLI path) cli.py, pipeline.py, matching/, rules/, verdict/
│
├── data/                  # publishers.json, books.json; data/images/ (gitignored photos)
├── tests/                 # offline, monkeypatched; 87 tests
└── scripts/               # evaluate.py (CLI-era; web eval arrives in roadmap M-2)
```

---

## Conventions

### Code Style

- Use type hints everywhere
- Pydantic models for all data structures
- Async only where FastAPI needs it; keep logic synchronous and simple
- f-strings for formatting
- Keep functions small and focused

### Naming

- Files: snake_case
- Classes: PascalCase
- Functions/variables: snake_case
- Constants: UPPER_SNAKE_CASE

### Imports

```python
# Standard library
from pathlib import Path
from datetime import datetime

# Third party
from pydantic import BaseModel
from fastapi import FastAPI

# Local
from bookscout.config import settings
from bookscout.extraction.schemas import BookExtraction
```

### Error Handling

- Return Result objects with success/error, don't raise for expected failures
  (`ExtractionResult`, `SearchJudgment(error=...)`)
- Raise exceptions for unexpected failures
- The request handler degrades gracefully — it always returns JSON, never a bare 500

### Testing

- Test each component in isolation, offline (no network); `monkeypatch` settings/clients
- Thread `db_path=tmp_path/...` through store functions for isolated SQLite
- Name tests: `test_<what>_<condition>_<expected>`

---

## Data Schemas

### BookExtraction (vision output) — `extraction/schemas.py`

```python
class BookExtraction(BaseModel):
    image_type: str | None = None          # cover|title_page|copyright_page|limitation_page|...
    title: str | None = None
    author: str | None = None
    publisher: str | None = None
    publisher_location: str | None = None
    year: int | None = None
    edition_statement: str | None = None
    printing_statement: str | None = None
    number_line: str | None = None
    number_line_first_digit: int | None = None
    copyright_year: int | None = None
    price: str | None = None
    limitation_statement: str | None = None  # e.g. "No. 1 of 250"
    bce_indicators: list[str] = []
    image_types_seen: list[str] = []         # all page types across merged photos
    raw_text: str | None = None
```

### SearchJudgment (judge output) — `search/schemas.py`

```python
class SearchJudgment(BaseModel):
    title / author / publisher / year
    edition_guess / printing_guess
    is_first_edition: bool | None
    confidence: float                        # 0..1
    value_low / value_high: int | None
    value_currency: str = "USD"
    value_basis: str | None
    explanation: str
    sources: list[Source]                    # cited URLs
    error: str | None                        # set on expected failure; degrade gracefully
```

The browser-facing response shape is assembled in `web/synthesize.py:build_response`; its
keys are a **frozen, additive-only contract** — see ROADMAP §4 (functionality preservation).

---

## Running it

```bash
# Install (dev)
make dev                       # pip install -e ".[dev]"

# One key powers vision + search
export ANTHROPIC_API_KEY=sk-ant-...

# Start the web app → http://127.0.0.1:8000
bookscout-web

# Quality gate (run before every PR)
make format && make lint && make test
```

Key env vars (all optional except the API key): `ANTHROPIC_API_KEY`,
`BOOKSCOUT_BACKEND` (vision backend), `BOOKSCOUT_SEARCH_PROVIDER`,
`BOOKSCOUT_WEB_HOST` / `BOOKSCOUT_WEB_PORT`, `BOOKSCOUT_VALUE_CONFIDENCE_THRESHOLD`,
`BOOKSCOUT_STORE_IMAGES` / `BOOKSCOUT_IMAGE_DIR`. See `config.py` for the full list.

---

## Development Workflow

1. **Find the next PR** in `ROADMAP.md` §8, then open its spec in `docs/plans/PHASE-*.md`.
2. **Follow the execution loop** in `docs/plans/README.md`: orient (re-verify cited code) →
   preflight → branch → work the breakdown checkpoint by checkpoint → validate (runbook) →
   **reflect (required)** → record (status table + phase-doc worklog + decision log).
3. **Add tests** in `tests/` (offline; mirror existing patterns).
4. **Run the gate:** `make format && make lint && make test` (plus `make eval-offline` once
   M-2 exists). Venv note: `PATH="$PWD/.venv/bin:$PATH" make …` if ruff/pytest aren't found.
5. **Done** = acceptance criteria checked, gate green, §4 invariants intact, worklog written,
   status updated.

Don't pull later phases forward. Each PR is independently shippable. A clean abort with a
worklog entry beats a forced merge (see the abort protocol in `docs/plans/README.md`).

---

## What NOT to Build (out of scope until the roadmap says so)

- **Knowledge-DB features before the eval harness exists** (Phase 2 gates Phase 4 — this is
  a locked decision)
- Serving an `unverified` knowledge fact as an authoritative answer (graded trust: it may
  only narrow a search)
- ML / embeddings / visual-similarity search (deferred until after the local provider, S-3)
- Hosted DB (PostgreSQL), user auth, multi-tenant accounts, public deployment
- Reviving/expanding the dormant CLI path (its `rules/` engine is reused in D-2; the CLI
  itself awaits decision point DP-1)
- New planning documents — direction changes go in the ROADMAP Decision log

See `ROADMAP.md` for the full plan.
