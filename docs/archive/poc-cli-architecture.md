# Book Scout POC — Architecture Specification *(archived)*

> ⚠️ **ARCHIVED — ORIGINAL CLI POC SPEC.** This specified the first proof-of-concept: an
> offline CLI (`extract → match → rules → verdict`) with a local Qwen/MLX model, 50 seed books
> and 6 publishers. That CLI still exists in the tree (`cli.py`, `pipeline.py`, `matching/`,
> `rules/`, `verdict/`) and still works, but it is **dormant** — the live product is the web
> app. See [`../../ROADMAP.md`](../../ROADMAP.md) for the plan of record. The publisher-rules
> engine specified here is scheduled to be revived for the live path (roadmap Phase 3).

---

## 1. Project Goal

Build a CLI tool that identifies rare book first editions from copyright page images.

**Input:** JPG/PNG image of a book's copyright page

**Output:** Verdict — is this a first edition first printing? With confidence and value estimate.

**Validation Target:** >80% accuracy on 20-30 test images

---

## 2. Hypothesis

**Naive approach (what we're beating):**
```
Image → VLM → "Is this a first edition?" → Unreliable guess
```

**Our approach:**
```
Image → VLM → Structured extraction → Match to database → Apply publisher rules → Verdict
```

First edition identification IS rule-based per publisher per era. We make the rules explicit.

---

## 3. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                              CLI                                 │
│  bookscout identify <image> [--verbose] [--json]                │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                           PIPELINE                               │
│  Orchestrates: Extract → Match → Rules → Verdict                │
└───────────────────────────────┬─────────────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
┌───────────────┐      ┌───────────────┐      ┌───────────────┐
│   EXTRACTOR   │      │    MATCHER    │      │  RULE ENGINE  │
│               │      │               │      │               │
│ VLM → struct  │      │ Fuzzy match   │      │ Evaluate pub  │
│ BookExtraction│      │ books.json    │      │ rules         │
└───────────────┘      └───────────────┘      └───────────────┘
        │                       │                       │
        └───────────────────────┼───────────────────────┘
                                ▼
                       ┌───────────────┐
                       │     JUDGE     │
                       │               │
                       │ Rules → Verdict│
                       └───────────────┘
```

---

## 4. Model

**Primary:** Qwen3-VL-8B-Instruct via MLX
- Dense 8B model, fits easily on M3 Max
- Good balance of speed and accuracy for POC

**Upgrade path:**
- Qwen3-VL-32B for better extraction accuracy
- Qwen3-VL-235B-A22B (MoE, 22B active) on Mac Studio for production

**MLX Note:** Check mlx-community on HuggingFace for pre-converted weights. If not available, may need to use transformers directly or convert.

---

## 5. Component Specifications

### 5.1 Extractor

**Purpose:** Extract structured fields from copyright page image.

**Input:** Image file path

**Output — BookExtraction:**

| Field | Type | Example |
|-------|------|---------|
| title | string? | "Foundation" |
| author | string? | "Isaac Asimov" |
| publisher | string? | "Gnome Press" |
| publisher_location | string? | "New York" |
| year | int? | 1951 |
| edition_statement | string? | "First Edition" |
| printing_statement | string? | "Third Printing" |
| number_line | string? | "1 3 5 7 9 10 8 6 4 2" |
| number_line_first_digit | int? | 1 |
| copyright_year | int? | 1951 |
| price | string? | "$2.95" |
| bce_indicators | list[string] | ["Book Club Edition"] |
| raw_text | string? | Full OCR text |

**Key behaviors:**
- Null for missing fields, not errors
- Extract text EXACTLY as printed
- Parse number_line → number_line_first_digit
- Detect BCE indicators (gutter codes, "Book Club Edition", missing DJ price)

---

### 5.2 Matcher

**Purpose:** Find matching book in reference database.

**Input:** BookExtraction

**Output — MatchResult:**
- matched: bool
- book_id: string?
- publisher_id: string?
- confidence: float

**Behaviors:**
- Fuzzy match on title (60%) + author (40%)
- Threshold: 70% to match
- Resolve publisher name → publisher_id via aliases

**Data:** `data/books.json`

---

### 5.3 Rule Engine

**Purpose:** Evaluate publisher-specific first edition rules.

**Input:** BookExtraction + publisher_id + year

**Output — list[RuleResult]:**
- rule_type: enum
- passed: bool
- evidence: string?
- explanation: string

**Rule types to implement:**

| Rule | What it checks |
|------|----------------|
| NUMBER_LINE_STARTS_WITH | First digit = expected |
| NUMBER_LINE_ABSENT | No number line (some pubs didn't use them) |
| REQUIRES_STATEMENT | Edition statement contains text |
| LETTER_CODE | Specific letter on page (Scribner's "A") |

**Data:** `data/publishers.json`

---

### 5.4 Judge

**Purpose:** Synthesize verdict from extraction + match + rules.

**Input:** BookExtraction, MatchResult, list[RuleResult]

**Output — Verdict:**
- is_first_edition: bool?
- is_first_printing: bool?
- confidence: float
- value_range: [low, high]?
- explanation: string
- rules_passed: list[string]
- rules_failed: list[string]
- warnings: list[string]

**Logic:**

| Condition | Result |
|-----------|--------|
| No match | Unknown, confidence 0.3 |
| BCE indicators | Not first, confidence 0.85 |
| All rules pass | First printing, confidence 0.90 |
| Some rules fail | Later printing, confidence 0.75 |

---

### 5.5 Pipeline

**Purpose:** Orchestrate stages, collect timing, save logs.

**Flow:** Extract → Match → Rules → Verdict

**Logging:** Save to `logs/{id}.json` with all intermediate results and timing.

---

### 5.6 CLI

**Commands:**

| Command | Purpose |
|---------|---------|
| `bookscout health` | Check model, data files |
| `bookscout identify <image>` | Run full pipeline |
| `bookscout identify <image> -v` | Verbose with rules |
| `bookscout identify <image> --json` | JSON output |

---

## 6. Data Specifications

### books.json

```json
{
  "books": {
    "foundation-1951": {
      "title": "Foundation",
      "author": "Isaac Asimov",
      "first_edition": {
        "publisher": "gnome-press",
        "year": 1951,
        "points": ["First Edition stated", "No number line"],
        "value_range": [2000, 8000]
      }
    }
  }
}
```

### publishers.json

```json
{
  "publishers": {
    "gnome-press": {
      "name": "Gnome Press",
      "aliases": ["Gnome", "GNOME PRESS"],
      "eras": [{
        "start_year": 1948,
        "end_year": 1958,
        "first_edition_rules": [
          {"rule_type": "REQUIRES_STATEMENT", "value": "First Edition", "description": "Must state First Edition"},
          {"rule_type": "NUMBER_LINE_ABSENT", "value": null, "description": "Gnome didn't use number lines"}
        ]
      }]
    }
  }
}
```

---

## 7. Publisher Rules

| Publisher | Era | Rules |
|-----------|-----|-------|
| **Gnome Press** | 1948-1958 | REQUIRES_STATEMENT "First Edition", NUMBER_LINE_ABSENT |
| **G.P. Putnam's** | 1950-1980 | REQUIRES_STATEMENT "First Edition", NUMBER_LINE_STARTS_WITH 1 |
| **Doubleday** | 1950-1970 | REQUIRES_STATEMENT "First Edition" |
| **Ballantine** | 1953-1970 | REQUIRES_STATEMENT "First Printing" |
| **Scribner's** | 1930-1970 | LETTER_CODE "A" |
| **Chilton** | 1960-1970 | REQUIRES_STATEMENT "First Edition" |

---

## 8. Book Corpus (50 titles)

Seed with Golden Age sci-fi across the 6 publishers:

- **Asimov (10):** Foundation trilogy + I Robot (Gnome), Caves of Steel etc. (Doubleday)
- **Heinlein (10):** Stranger, Moon, Starship Troopers (Putnam), juveniles (Scribner's)
- **Bradbury (8):** Martian Chronicles (Doubleday), Fahrenheit 451 (Ballantine)
- **Clarke (8):** Childhood's End (Ballantine), Sands of Mars (Gnome)
- **Herbert (4):** Dune (Chilton!), sequels (Putnam)
- **PKD (5):** High Castle (Putnam), Do Androids Dream (Doubleday)
- **Others (5):** Canticle for Leibowitz, Left Hand of Darkness, Slaughterhouse-Five, etc.

---

## 9. File Structure

```
book-scout-poc/
├── README.md
├── DEVELOPMENT_PLAN.md
├── pyproject.toml
├── Makefile
├── src/bookscout/
│   ├── __init__.py
│   ├── cli.py
│   ├── config.py
│   ├── pipeline.py
│   ├── extraction/
│   ├── matching/
│   ├── rules/
│   ├── verdict/
│   ├── models/
│   └── data/
├── data/
│   ├── books.json
│   ├── publishers.json
│   └── test_images/
├── logs/
├── tests/
└── scripts/
    └── evaluate.py
```

---

## 10. Success Criteria

1. Extraction reliably pulls structured fields from copyright pages
2. Matching finds correct book >90% of time
3. Rules correctly distinguish first from later printings
4. Verdict accuracy >80% on test set
5. Confidence correlates with correctness
