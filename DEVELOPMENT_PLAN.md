# Book Scout POC — Development Plan

> **For Claude Code:** Build each phase to completion before moving on. Refer to `docs/ARCHITECTURE.md` for specifications.

---

## Overview

| What | Value |
|------|-------|
| **Goal** | Validate structured extraction + rules beats naive VLM guessing |
| **Scope** | 50 sci-fi books, 6 publishers, CLI only |
| **Model** | Qwen3-VL-8B-Instruct via MLX |
| **Success** | >80% verdict accuracy on test set |

---

## Phases

| Phase | Goal | Est. Time |
|-------|------|-----------|
| 1 | Project scaffold + model client | 2-3 hours |
| 2 | Seed reference data | 2-3 hours |
| 3 | Extraction component | 3-4 hours |
| 4 | Matching + rules | 3-4 hours |
| 5 | Verdict + CLI | 2-3 hours |
| 6 | Evaluation | 2-3 hours |

---

# Phase 1: Project Setup

**Goal:** Working project with model client that can run inference.

## Tasks

### 1.1 Create project scaffold

Create the directory structure:
```
book-scout-poc/
├── src/bookscout/
│   ├── __init__.py
│   └── config.py
├── data/
├── logs/
├── tests/
├── scripts/
├── pyproject.toml
├── Makefile
└── README.md
```

### 1.2 Set up pyproject.toml

Dependencies needed:
- Python 3.11+
- pydantic and pydantic-settings
- typer (CLI)
- rich (pretty output)
- pillow (image handling)
- thefuzz (fuzzy matching)
- MLX packages for model inference

Include dev dependencies: pytest, ruff

Make the package installable with `pip install -e .`

Create a `bookscout` CLI entry point.

### 1.3 Create config module

Use pydantic-settings for configuration:
- Project paths (data, logs, models)
- Model path setting
- Inference settings (temperature, max_tokens)

Load from `.env` file if present.

### 1.4 Create model client

Build an MLX client for Qwen3-VL inference. It should:
- Load model once, reuse for multiple calls
- Accept image bytes + text prompt
- Return model output as string
- Handle vision model input format

**Important:** Qwen3-VL may need specific setup. Check:
- mlx-community on HuggingFace for pre-converted weights
- mlx-vlm package if available
- May need to use transformers with MLX backend

Include a health check method.

### 1.5 Create basic CLI

Use typer to create CLI with:
- `bookscout health` — check model loads, data files exist
- Placeholder for `bookscout identify` command

### 1.6 Create Makefile

Include targets:
- `install` — pip install -e .
- `dev` — pip install -e ".[dev]"
- `test` — pytest
- `lint` — ruff check
- `format` — ruff format

## Phase 1 Success Criteria

- [ ] `pip install -e .` works
- [ ] `bookscout health` runs
- [ ] Model loads and can generate text from an image
- [ ] Project structure matches spec

---

# Phase 2: Seed Reference Data

**Goal:** Create books.json and publishers.json with 50 books and 6 publishers.

## Tasks

### 2.1 Create publishers.json

Create the 6 publishers with their era-specific rules:

**Gnome Press (1948-1958)**
- Rules: REQUIRES_STATEMENT "First Edition", NUMBER_LINE_ABSENT
- Aliases: ["Gnome", "GNOME PRESS", "Gnome Press, Inc."]

**G.P. Putnam's Sons (1950-1980)**
- Rules: REQUIRES_STATEMENT "First Edition", NUMBER_LINE_STARTS_WITH 1
- Aliases: ["Putnam", "Putnams", "Putnam's"]

**Doubleday (1950-1970)**
- Rules: REQUIRES_STATEMENT "First Edition"
- Aliases: ["Doubleday", "Doubleday and Company", "Doubleday, Doran"]

**Ballantine Books (1953-1970)**
- Rules: REQUIRES_STATEMENT "First Printing" (NOT "First Edition")
- Aliases: ["Ballantine"]

**Charles Scribner's Sons (1930-1970)**
- Rules: LETTER_CODE "A"
- Aliases: ["Scribner's", "Scribners", "Charles Scribner"]

**Chilton Books (1960-1970)**
- Rules: REQUIRES_STATEMENT "First Edition"
- Aliases: ["Chilton", "Chilton Company"]

### 2.2 Create books.json

Create 50 books. For each book include:
- id (slug format: "foundation-1951")
- title
- author
- first_edition object:
  - publisher (publisher id)
  - year
  - points (human-readable identification notes)
  - value_range [low, high] in USD

**Books to include (see ARCHITECTURE.md Section 8 for full list):**
- 10 Asimov titles
- 10 Heinlein titles
- 8 Bradbury titles
- 8 Clarke titles
- 4 Herbert titles
- 5 PKD titles
- 5 other notable titles

Use accurate first edition publisher and year data.

### 2.3 Create data loader

Create a data loading module that:
- Loads publishers.json and books.json
- Caches loaded data (load once)
- Provides helper functions:
  - get_publisher(id)
  - get_book(id)
  - get_publisher_by_name(name) — match name or alias
  - search_books(title, author) — fuzzy search

### 2.4 Add data tests

Write tests to verify:
- JSON files load without error
- All 6 publishers present
- All 50 books present
- Publisher lookup by alias works
- Book search returns results

## Phase 2 Success Criteria

- [ ] publishers.json has 6 publishers with correct rules
- [ ] books.json has 50 books with accurate data
- [ ] Data loader works
- [ ] `bookscout health` confirms data files found
- [ ] Tests pass

---

# Phase 3: Extraction

**Goal:** Extract structured BookExtraction from copyright page images.

## Tasks

### 3.1 Create extraction schemas

Define Pydantic models:

**BookExtraction** — the structured output (see ARCHITECTURE.md 5.1)

**ExtractionResult** — wrapper containing:
- success: bool
- extraction: BookExtraction or None
- error: string if failed
- raw_response: model's raw output
- extraction_time_ms: timing

### 3.2 Create extraction prompt

Design a prompt that:
- Explains the task clearly
- Specifies the exact JSON schema to output
- Instructs to preserve exact text as printed
- Instructs to use null for missing fields
- Instructs to extract number_line AND parse first digit
- Instructs to look for BCE indicators

Request JSON-only output with no markdown or explanation.

### 3.3 Create extractor

Build the extractor component:
- Takes image path as input
- Loads image, calls model with prompt
- Parses JSON response into BookExtraction
- Handles JSON parsing errors (try to extract JSON from response)
- Returns ExtractionResult with timing

### 3.4 Add extraction CLI command

Add to CLI:
- `bookscout extract <image>` — run extraction only, show result
- `bookscout extract <image> --json` — output raw JSON

Useful for testing extraction in isolation.

### 3.5 Test extraction

Get 2-3 sample copyright page images. Test that:
- Key fields extract correctly (title, author, publisher, year)
- Number line parses correctly
- Edition statement captured exactly
- BCE indicators detected when present

Iterate on prompt if needed.

## Phase 3 Success Criteria

- [ ] BookExtraction schema defined
- [ ] Extractor produces structured output
- [ ] `bookscout extract <image>` works
- [ ] Key fields extract correctly on test images
- [ ] Number line parsing works

---

# Phase 4: Matching + Rules

**Goal:** Match extractions to books and evaluate publisher rules.

## Tasks

### 4.1 Create matching schemas

Define:

**MatchResult**
- matched: bool
- book_id: string or None
- book: the book data if matched
- publisher_id: string or None
- confidence: float
- match_details: string explanation

### 4.2 Create matcher

Build matcher that:
- Takes BookExtraction
- Fuzzy searches books by title (60%) + author (40%)
- Returns best match above 70% threshold
- Resolves publisher name to publisher_id using aliases
- Returns MatchResult

Use thefuzz library for fuzzy matching.

### 4.3 Create rules schemas

Define:

**RuleType** — enum of rule types:
- NUMBER_LINE_STARTS_WITH
- NUMBER_LINE_ABSENT
- REQUIRES_STATEMENT
- LETTER_CODE

**RuleResult**
- rule_type: RuleType
- rule_description: string
- passed: bool
- evidence: what was found
- explanation: human-readable result

### 4.4 Create rule engine

Build rule engine that:
- Takes BookExtraction + publisher_id + optional year
- Looks up applicable rules for publisher and era
- Evaluates each rule against extraction
- Returns list of RuleResult

Implement each rule type:
- NUMBER_LINE_STARTS_WITH: compare number_line_first_digit to expected
- NUMBER_LINE_ABSENT: verify number_line is null
- REQUIRES_STATEMENT: check if edition_statement contains text
- LETTER_CODE: search raw_text for the letter (Scribner's "A")

### 4.5 Test matching and rules

Write tests:
- Matcher finds correct book for known titles
- Matcher handles slight misspellings
- Rules pass for first editions
- Rules fail for later printings
- Publisher alias resolution works

## Phase 4 Success Criteria

- [ ] Matcher finds correct books
- [ ] Publisher resolution by alias works
- [ ] Rule engine evaluates all rule types
- [ ] Rules correctly identify first vs later printings

---

# Phase 5: Verdict + CLI

**Goal:** Generate verdicts and complete CLI.

## Tasks

### 5.1 Create verdict schemas

Define:

**Verdict**
- book_id: string or None
- title, author, publisher, year
- is_first_edition: bool or None
- is_first_printing: bool or None
- printing_number: int or None
- confidence: float
- value_range: [low, high] or None
- explanation: string
- rules_passed: list of strings
- rules_failed: list of strings
- warnings: list of strings
- in_database: bool

**ProcessingLog**
- log_id: string
- timestamp
- image_path
- extraction result
- match result
- rules applied
- verdict
- timing per stage
- model used

### 5.2 Create judge

Build judge that:
- Takes BookExtraction, MatchResult, list of RuleResult
- Applies decision logic (see ARCHITECTURE.md 5.4)
- Calculates confidence
- Gets value range from book data if available
- Returns Verdict

### 5.3 Create pipeline

Build orchestrator that:
- Takes image path
- Runs: Extract → Match → Rules → Verdict
- Collects timing for each stage
- Creates ProcessingLog
- Saves log to logs/{id}.json
- Returns Verdict + ProcessingLog

### 5.4 Complete CLI

Implement `bookscout identify <image>`:
- Run full pipeline
- Display verdict nicely:
  - Title/author
  - Publisher/year
  - First edition status with confidence
  - Value estimate if available
  - Warnings

Add flags:
- `--verbose` / `-v`: show each rule pass/fail, timing
- `--json`: output full verdict as JSON
- `--no-log`: skip saving log file

### 5.5 Polish CLI output

Make output clear and readable:
- Use rich for formatting
- Color code: green for first edition, yellow for later, red for not first
- Show confidence as percentage
- Format value range nicely

## Phase 5 Success Criteria

- [ ] Verdict generated correctly
- [ ] Pipeline runs end-to-end
- [ ] Logs saved to files
- [ ] `bookscout identify <image>` produces nice output
- [ ] Verbose mode shows rule details
- [ ] JSON output works

---

# Phase 6: Evaluation

**Goal:** Measure accuracy on test set.

## Tasks

### 6.1 Gather test images

Collect 20-30 copyright page images:
- 8-10 known first editions
- 8-10 known later printings
- 2-3 book club editions
- 2-3 books not in database

Store in data/test_images/

### 6.2 Create test manifest

Create data/test_manifest.json:
```json
{
  "test_cases": [
    {
      "image": "foundation_1951_first.jpg",
      "expected": {
        "book_id": "foundation-1951",
        "is_first_printing": true
      }
    }
  ]
}
```

### 6.3 Create evaluation script

Build scripts/evaluate.py:
- Load test manifest
- Run pipeline on each test image
- Compare verdict to expected
- Calculate metrics:
  - Match accuracy
  - Verdict accuracy
  - BCE detection rate
  - False positive rate (later called first)
  - False negative rate (first called later)
- Print results table

### 6.4 Run evaluation

Run evaluation, document results.

If accuracy < 80%:
- Analyze failure patterns
- Improve extraction prompt
- Fix rule logic
- Re-run

### 6.5 Document results

Create RESULTS.md with:
- Final accuracy numbers
- Failure analysis
- What worked, what didn't
- Recommendations for full system

## Phase 6 Success Criteria

- [ ] Test set of 20+ images
- [ ] Evaluation script runs
- [ ] Match accuracy >90%
- [ ] Verdict accuracy >80%
- [ ] Results documented

---

## Summary: What Claude Code Should Build

1. **Project scaffold** with pyproject.toml, CLI entry point
2. **MLX model client** for Qwen3-VL-8B inference
3. **Data files** (books.json, publishers.json) with 50 books, 6 publishers
4. **Extractor** — VLM → structured BookExtraction
5. **Matcher** — fuzzy match to book database
6. **Rule Engine** — evaluate publisher-specific rules
7. **Judge** — synthesize verdict from rules
8. **Pipeline** — orchestrate stages, log results
9. **CLI** — health, identify commands with nice output
10. **Evaluation** — script to measure accuracy

All specs in `docs/ARCHITECTURE.md`. Build phase by phase, test as you go.
