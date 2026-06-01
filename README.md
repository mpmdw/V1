# Book Scout

> Identify rare-book first editions from a photo — what the page shows, the edition/printing,
> and an estimated value, with cited sources.

## Run Locally

```bash
cd V1
# the repo already has a .venv with deps; otherwise:  pip install -e ".[dev]"
echo 'ANTHROPIC_API_KEY=sk-ant-...' > .env     # one key powers vision + search
.venv/bin/bookscout-web                         # → http://127.0.0.1:8000
```

Open **http://127.0.0.1:8000** and upload a photo of the **copyright page** (back of the
title page). Adding the title page and dust-jacket flap too gives the most confident result —
the app merges fields across photos. First run with no `.venv`? Use `pip install -e ".[dev]"`
first. Full setup/run notes: **[WEB_BETA.md](WEB_BETA.md)**.

> **Privacy/security:** while it runs on `127.0.0.1` the key never leaves your Mac or reaches
> the browser. Key-exposure concerns only apply if you later deploy to a public server.

---

## Current Status — Working Web Beta (June 2026)

BookScout began as the CLI proof-of-concept specified at the bottom of this file and has
since grown into a **working web app**. You upload photo(s) of a book; it reads the page with
Claude vision, researches the edition and value with web search, and returns a sourced
verdict. See **[WEB_BETA.md](WEB_BETA.md)** for full setup/run notes.

**✅ Verified end-to-end on a real iPhone photo:** *The Three-Body Problem* (Tor, 2014) →
*First edition, ~95% confidence, ~$100–$400*, with dealer-listing sources — read straight
from a HEIC photo of the copyright page.

### How it works now

```
Upload photo(s)
   → Claude vision reads each page → structured fields          (models/vlm_client.py, extraction/)
   → merge + deterministic "spotted elements" (number line…)    (web/spotting.py)
   → insufficient text? → "not enough to go on" + what to shoot  (web/synthesize.py)
   → ONE Claude call: web_search + a forced judgment tool        (search/agent.py)
   → synthesize verdict (value gated by confidence) + sources    (web/synthesize.py)
   → persist as text (SQLite)                                    (store/db.py)
```

Key difference from the original POC: the web beta is **not limited to a hardcoded book
list** — the search agent researches whatever it sees, so it works on (more or less) any
book, not just the seed titles. (See **[Run Locally](#run-locally)** above to start it.)

### How we got here

| Stage | What was built |
|-------|----------------|
| Assessment | Repo was a Phase-1 scaffold — config + model client only; no working pipeline, no data. |
| CLI MVP | Full extract → match → rules → verdict pipeline as a vertical slice (2 publishers, ~10 books) with tests. |
| Web beta | FastAPI upload page + SQLite; swapped the model layer to **Claude** (one `ANTHROPIC_API_KEY` for vision + search). |
| Research agent | Replaced the hardcoded DB lookup with a **web-search agent** returning a sourced, value-bearing judgment. |
| Hardening | HEIC (iPhone) support, image downscaling, robust JSON via a **forced tool call**, single-call search to respect rate limits, 429 retries, and "what to photograph next" guidance. |

Current test suite: **62 passing** (`make test`). The model layer is pluggable — Claude
(default), OpenRouter, or local `transformers` — selected by `BOOKSCOUT_BACKEND`.

### Likely next steps

- **Show history in the UI.** Every lookup is already saved to SQLite (`store/db.py`,
  `/api/history`); surface it on the page as a "past scans" list.
- **Camera capture.** Add the Firefox `getUserMedia` flow so you can hold a book to the
  webcam instead of uploading files.
- **Calibrate on your own shelf.** Run more real books through it and tune the confidence
  wording and the value-confidence threshold (`BOOKSCOUT_VALUE_CONFIDENCE_THRESHOLD`).
- **Rate-limit headroom.** Web search is token-hungry; rapid lookups can hit the Anthropic
  30k-tokens/minute limit (handled with a friendly retry/message). Raise the plan tier for
  heavier use.
- **Deployment.** If hosting publicly, move the key to server-side secrets and add basic
  auth/rate limiting — this is where the key-security question becomes real.
- **Persist image features (ambitious).** Currently only text is stored; logging image
  crops/embeddings would enable learning from past scans over time.

---

## Original POC Specification

> The sections below are the founding proof-of-concept spec. The CLI (`bookscout identify`)
> and its small seed dataset still exist; the live product is the web beta described above.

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
