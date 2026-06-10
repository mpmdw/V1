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

You upload photo(s) of a book; it reads the pages with Claude vision, researches the edition
and value with web search, and returns a sourced, confidence-scored verdict. Sessions let a
follow-up photo (e.g. the copyright page) refine the same verdict.

**✅ Verified end-to-end on a real iPhone photo:** *The Three-Body Problem* (Tor, 2014) →
*First edition, ~95% confidence, ~$100–$400*, with dealer-listing sources — read straight
from a HEIC photo of the copyright page.

### How it works

```
Upload photo(s)
   → Claude vision reads each page → structured fields          (models/vlm_client.py, extraction/)
   → merge + deterministic "spotted elements" (number line…)    (web/spotting.py)
   → insufficient text? → "not enough to go on" + what to shoot  (web/synthesize.py)
   → resolve cheapest-first: knowledge → rules → online search   (web/resolve.py; 1–2 land per ROADMAP)
   → ONE Claude call: web_search + a forced judgment tool        (search/agent.py)
   → synthesize verdict (evidence + value gating) + sources      (web/synthesize.py)
   → persist text + photos (SQLite + content-addressed store)    (store/)
```

Nothing is hardcoded per book — the search agent researches whatever it sees. Evidence is
gated: a cover identifies the *work*; only a copyright/limitation page establishes the
*edition* (cover-only verdicts are capped and ask for the copyright page). Every run carries
a full audit trail (`analysis_log`: per-photo fields, provenance, signals, timing).

Current test suite: **87 tests** (`make test`), all offline. The model layer is pluggable —
Claude (default), OpenRouter, or local `transformers` — selected by `BOOKSCOUT_BACKEND`.

### How we got here

| Stage | What was built |
|-------|----------------|
| Assessment | Repo was a Phase-1 scaffold — config + model client only; no working pipeline, no data. |
| CLI MVP | Full extract → match → rules → verdict pipeline as a vertical slice (2 publishers, ~10 books) with tests. |
| Web beta | FastAPI upload page + SQLite; swapped the model layer to **Claude** (one `ANTHROPIC_API_KEY` for vision + search). |
| Research agent | Replaced the hardcoded DB lookup with a **web-search agent** returning a sourced, value-bearing judgment. |
| Hardening | HEIC (iPhone) support, image downscaling, robust JSON via a **forced tool call**, single-call search to respect rate limits, 429 retries, "what to photograph next" guidance. |
| Evidence & audit | Image-type classification + evidence gating (PR-1), capability layer + resolve seam (PR-2), content-addressed image store (PR-3a), per-image provenance + analysis log (PR-3b). |

### What's next

The full phased plan — foundations → measurement → publisher-aware signals → knowledge DB →
local-first — lives in **[ROADMAP.md](ROADMAP.md)** (single source of truth, with per-PR
acceptance criteria and a decision log). Highlights:

- **Measure first:** a golden set + eval harness for the live path, so confidence thresholds
  and the learning loop are calibrated against ground truth instead of vibes.
- **Learn safely:** confident online results become an **edition-keyed** knowledge DB with
  graded trust (unverified → recurring → user-confirmed) consulted *before* paying for search.
- **Local-first payoff:** once knowledge + publisher rules resolve enough scans, a local
  provider drops in behind the existing seam.

---

## History

BookScout has been through three planning generations: an ambitious local-first vision
(Mac Studio + MLX model fleet), a CLI proof-of-concept (structured extraction + publisher
rules over a 50-book corpus), and the current web app. The superseded specs are preserved —
with banners explaining their status — in **[docs/archive/](docs/archive/README.md)**.
Do not build from them; the plan of record is [ROADMAP.md](ROADMAP.md).

## Documentation

| Document | Purpose |
|----------|---------|
| **[ROADMAP.md](ROADMAP.md)** | Single source of truth: settled direction, phase index, status table, decision log |
| **[docs/plans/](docs/plans/README.md)** | Agent-ready execution specs per phase (checkpoints, validation runbooks, reflection) + the [feature catalog](docs/plans/FEATURES.md) |
| **[CLAUDE.md](CLAUDE.md)** | Project context + conventions for agent-driven development |
| **[WEB_BETA.md](WEB_BETA.md)** | Web app setup/run notes |
| **[docs/archive/](docs/archive/README.md)** | Superseded plans (history only) |
