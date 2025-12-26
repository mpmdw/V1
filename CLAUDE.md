# CLAUDE.md

> Project context and guidelines for Claude Code

## Project: Book Scout POC

A CLI tool that identifies rare book first editions from copyright page images using structured extraction + publisher rules.

**This is a proof of concept.** Keep it simple. No over-engineering.

---

## Quick Context

**What we're building:**
```
Copyright page image → VLM extraction → Match to database → Apply publisher rules → Verdict
```

**Why this approach:**
First edition identification is rule-based per publisher per era. Instead of asking an LLM "is this a first edition?" (unreliable), we extract structured fields and apply explicit rules.

**Scope:**
- 50 sci-fi books (Asimov, Heinlein, Bradbury, Clarke, Herbert, PKD)
- 6 publishers with era-specific rules
- CLI only, all local
- Single model: Qwen3-VL-8B via MLX

---

## Key Documents

| Document | Read When |
|----------|-----------|
| `DEVELOPMENT_PLAN.md` | **Start here.** Phases and tasks. |
| `docs/ARCHITECTURE.md` | Component specs, schemas, rules. |

Work through DEVELOPMENT_PLAN.md phase by phase. Each phase builds on the previous.

---

## Tech Stack

| What | Use |
|------|-----|
| Python | 3.11+ |
| CLI | typer |
| Config | pydantic-settings |
| Output | rich |
| Fuzzy matching | thefuzz |
| Model inference | MLX (Apple Silicon) |
| Model | Qwen3-VL-8B-Instruct |
| Testing | pytest |
| Linting | ruff |

---

## Project Structure

```
book-scout-poc/
├── CLAUDE.md              ← You are here
├── README.md
├── DEVELOPMENT_PLAN.md    ← Phases and tasks
├── pyproject.toml
├── Makefile
│
├── src/bookscout/
│   ├── __init__.py
│   ├── cli.py             # Typer CLI
│   ├── config.py          # Settings
│   ├── pipeline.py        # Orchestrator
│   │
│   ├── extraction/        # VLM → BookExtraction
│   │   ├── __init__.py
│   │   ├── extractor.py
│   │   ├── prompts.py
│   │   └── schemas.py
│   │
│   ├── matching/          # Fuzzy match to books.json
│   │   ├── __init__.py
│   │   ├── matcher.py
│   │   └── schemas.py
│   │
│   ├── rules/             # Publisher rule engine
│   │   ├── __init__.py
│   │   ├── engine.py
│   │   └── schemas.py
│   │
│   ├── verdict/           # Generate final verdict
│   │   ├── __init__.py
│   │   ├── judge.py
│   │   └── schemas.py
│   │
│   ├── models/            # MLX client
│   │   ├── __init__.py
│   │   └── mlx_client.py
│   │
│   └── data/              # Data loaders
│       ├── __init__.py
│       └── loader.py
│
├── data/
│   ├── books.json         # 50 reference books
│   ├── publishers.json    # 6 publishers with rules
│   ├── test_images/       # Test copyright pages
│   └── test_manifest.json # Expected results
│
├── logs/                  # Processing logs (gitignored)
│
├── tests/
│   ├── __init__.py
│   ├── test_extraction.py
│   ├── test_matching.py
│   ├── test_rules.py
│   └── test_verdict.py
│
└── scripts/
    └── evaluate.py        # Run evaluation on test set
```

---

## Conventions

### Code Style

- Use type hints everywhere
- Pydantic models for all data structures
- Async not needed for POC (keep it simple)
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
import typer

# Local
from bookscout.config import settings
from bookscout.extraction.schemas import BookExtraction
```

### Error Handling

- Return Result objects with success/error, don't raise for expected failures
- Raise exceptions for unexpected failures
- Log errors with context

### Testing

- Test each component in isolation
- Use fixtures for sample data
- Name tests: `test_<what>_<condition>_<expected>`

---

## Model Notes

**Primary model:** Qwen3-VL-8B-Instruct

Check for MLX support:
1. Look on mlx-community at HuggingFace for pre-converted weights
2. Check if mlx-vlm package supports Qwen3-VL
3. May need to use transformers with device_map="mps" as fallback

The model client should:
- Load model once at startup
- Reuse for all inference calls
- Accept image bytes + text prompt
- Return generated text

---

## Data Schemas

### BookExtraction (VLM output)

```python
class BookExtraction(BaseModel):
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
    bce_indicators: list[str] = []
    raw_text: str | None = None
```

### Verdict (final output)

```python
class Verdict(BaseModel):
    book_id: str | None = None
    title: str
    author: str
    publisher: str | None = None
    year: int | None = None
    is_first_edition: bool | None = None
    is_first_printing: bool | None = None
    confidence: float
    value_range: tuple[int, int] | None = None
    explanation: str
    rules_passed: list[str] = []
    rules_failed: list[str] = []
    warnings: list[str] = []
```

See `docs/ARCHITECTURE.md` for complete schemas.

---

## Publisher Rules Quick Reference

| Publisher | Era | Rule |
|-----------|-----|------|
| Gnome Press | 1948-1958 | "First Edition" + no number line |
| Putnam | 1950-1980 | "First Edition" + number line starts with 1 |
| Doubleday | 1950-1970 | "First Edition" stated |
| Ballantine | 1953-1970 | "First Printing" (not "First Edition") |
| Scribner's | 1930-1970 | Letter "A" on copyright page |
| Chilton | 1960-1970 | "First Edition" stated |

---

## CLI Commands

```bash
# Check system health
bookscout health

# Identify a book (full pipeline)
bookscout identify copyright_page.jpg

# Verbose output with rule details
bookscout identify copyright_page.jpg --verbose

# JSON output
bookscout identify copyright_page.jpg --json

# Extraction only (for debugging)
bookscout extract copyright_page.jpg
```

---

## Development Workflow

1. **Read the phase** in DEVELOPMENT_PLAN.md
2. **Build the components** for that phase
3. **Test** that phase works
4. **Move to next phase**

Don't jump ahead. Each phase builds on the previous.

---

## Success Criteria

The POC succeeds if:
1. Extraction reliably pulls structured fields from images
2. Matching finds correct book >90% of time
3. Rules correctly distinguish first from later printings
4. **Verdict accuracy >80%** on test set
5. Confidence correlates with correctness

---

## Common Tasks

### Adding a new book

Add to `data/books.json`:
```json
"book-id-year": {
  "title": "Book Title",
  "author": "Author Name",
  "first_edition": {
    "publisher": "publisher-id",
    "year": 1965,
    "points": ["identification notes"],
    "value_range": [1000, 5000]
  }
}
```

### Adding a publisher rule

Add to publisher's era in `data/publishers.json`:
```json
{
  "rule_type": "NUMBER_LINE_STARTS_WITH",
  "value": 1,
  "description": "Number line must begin with 1"
}
```

### Running evaluation

```bash
python scripts/evaluate.py
```

---

## What NOT to Build (Out of Scope)

- Web API (FastAPI)
- Web UI
- Database (PostgreSQL)
- Layer decomposition
- API review (Claude/Gemini/GPT)
- Training pipeline
- User authentication

This is a **proof of concept**. Keep it minimal.

---

## Getting Help

- Component specs → `docs/ARCHITECTURE.md`
- Phase tasks → `DEVELOPMENT_PLAN.md`
- Publisher rules → Section 7 of ARCHITECTURE.md
- Book list → Section 8 of ARCHITECTURE.md
