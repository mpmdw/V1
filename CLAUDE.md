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
page establishes the *edition*.

> **Note:** an earlier CLI/MLX/Qwen proof-of-concept (offline `extract → match → rules →
> verdict`) still lives in the tree (`cli.py`, `pipeline.py`, `matching/`, `rules/`, `verdict/`)
> but is **dormant** — not wired into the web flow. New work targets the web app.

---

## Key Documents

| Document | Read When |
|----------|-----------|
| `ROADMAP.md` | **Start here.** North-star architecture, locked decisions, and the PR-by-PR plan with acceptance criteria. |
| `ARCHITECTURE.md` | Older component specs/schemas (CLI-era; partly historical). |
| `PLAN_LEARNING_AND_LOGGING.md` | Background on shipped evidence gating + the planned learning backend. |

Work through `ROADMAP.md` one PR at a time. Each PR is self-contained and lists its own
acceptance criteria.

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
bookscout/
├── CLAUDE.md              ← You are here
├── ROADMAP.md             ← Start here: plan + PRs
├── README.md
├── pyproject.toml
├── Makefile
│
├── src/bookscout/
│   ├── config.py          # Settings (pydantic-settings)
│   │
│   ├── web/               # The live app
│   │   ├── app.py         # FastAPI: /api/identify, /api/history, / (upload UI)
│   │   ├── server.py      # `bookscout-web` entry point
│   │   ├── spotting.py    # merge_extractions, spotted_elements, number_line_signal, gating
│   │   ├── synthesize.py  # build_response: evidence gating + value gating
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
│   ├── models/            # pluggable vision backends
│   │   └── vlm_client.py  # get_vlm_client(); anthropic|openrouter|transformers
│   │
│   ├── store/             # SQLite persistence
│   │   └── db.py          # submissions + sessions tables
│   │
│   ├── data/loader.py     # reference-data loaders (CLI-era)
│   │
│   └── (dormant CLI path) cli.py, pipeline.py, matching/, rules/, verdict/
│
├── data/                  # books.json, publishers.json, test_manifest.json
├── tests/
└── scripts/evaluate.py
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

The browser-facing response shape is assembled in `web/synthesize.py:build_response`.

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
`BOOKSCOUT_WEB_HOST` / `BOOKSCOUT_WEB_PORT`, `BOOKSCOUT_VALUE_CONFIDENCE_THRESHOLD`. See
`config.py` for the full list. (PR-3a adds `BOOKSCOUT_STORE_IMAGES` / `BOOKSCOUT_IMAGE_DIR`.)

---

## Development Workflow

1. **Read the next PR** in `ROADMAP.md`.
2. **Branch**, build only that PR's scope.
3. **Add tests** in `tests/` (offline; mirror existing patterns).
4. **Run** `make format && make lint && make test`.
5. **Update the status table** in `ROADMAP.md` and open the PR.

Don't pull later phases forward. Each PR is independently shippable.

---

## What NOT to Build (out of scope until the roadmap says so)

- ML / embeddings / similarity search (deferred to the local-provider phase)
- Hosted DB (PostgreSQL), user auth, multi-tenant accounts
- Reviving/expanding the dormant CLI path

See `ROADMAP.md` for the full plan.
