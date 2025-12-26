# Book Scout POC

> Proof of Concept: Golden Age Sci-Fi First Edition Identifier

## Goal

Validate that **structured extraction + publisher rules** beats naive VLM guessing for rare book identification.

## Approach

```
Image → Qwen3-VL → Structured Extraction → Match Database → Apply Rules → Verdict
```

Instead of asking "is this a first edition?", we:
1. Extract fields (title, author, publisher, number line, edition statement)
2. Match to known book in database
3. Apply publisher-specific rules (e.g., "Putnam first editions have number line starting with 1")
4. Generate verdict based on rule evaluation

## Scope

- **50 books** — Golden Age sci-fi (Asimov, Heinlein, Bradbury, Clarke, Herbert, PKD)
- **6 publishers** — Gnome Press, Putnam, Doubleday, Ballantine, Scribner's, Chilton
- **1 model** — Qwen3-VL-8B-Instruct via MLX
- **CLI only** — No API, no web UI

## Success Metric

>80% verdict accuracy on test set of 20-30 known books.

## Quick Start

```bash
pip install -e ".[dev]"
bookscout health
bookscout identify copyright_page.jpg -v
```

## Documentation

| Document | Purpose |
|----------|---------|
| **DEVELOPMENT_PLAN.md** | Phases and tasks for Claude Code |
| **docs/ARCHITECTURE.md** | Component specs, data schemas, rules |

## Model Options

| Model | Type | Notes |
|-------|------|-------|
| Qwen3-VL-8B | Dense | Default for POC, fits easily |
| Qwen3-VL-32B | Dense | Better accuracy |
| Qwen3-VL-235B-A22B | MoE (22B active) | Production quality |

## Publisher Rules

| Publisher | Era | First Edition Rule |
|-----------|-----|-------------------|
| Gnome Press | 1948-1958 | "First Edition" stated, no number line |
| G.P. Putnam's | 1950-1980 | "First Edition" + number line starts with 1 |
| Doubleday | 1950-1970 | "First Edition" stated |
| Ballantine | 1953-1970 | "First Printing" (not "First Edition") |
| Scribner's | 1930-1970 | Letter "A" on copyright page |
| Chilton | 1960-1970 | "First Edition" stated |

## Example Output

```
$ bookscout identify foundation_1951.jpg -v

Foundation by Isaac Asimov
───────────────────────────
Publisher:    Gnome Press
Year:         1951
Edition:      First Edition, First Printing ✓
Confidence:   92%
Est. Value:   $2,000 - $8,000

Rules:
  ✓ Edition statement contains "First Edition"
  ✓ No number line present (expected for Gnome Press)

Log saved: logs/a1b2c3d4.json
```

## What This Proves

If POC succeeds:
- Structured extraction works with local VLM
- Publisher rules add signal over naive guessing
- Approach scales (just add more books/rules)

Path to full system: 50 → 5,000 books, add layer decomposition, add API review layer.
