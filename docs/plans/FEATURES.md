# BookScout — Feature Catalog

> Point an agent here with "work on feature X". Lookup rules: **Planned** features carry
> their PR id (e.g. `F-2`) → go to the phase doc and follow the
> [execution protocol](README.md). **Backlog** features carry `B-#` ids and have no spec
> yet → follow the scheduling protocol at the bottom. **Rejected** ideas are not built
> without a decision-log reversal. Status truth lives in [ROADMAP §8](../../ROADMAP.md);
> this catalog is updated at every phase exit review.

## Shipped

| Feature | Where it lives | Notes |
|---------|----------------|-------|
| Multi-photo identify + sessions | `web/app.py` (`/api/identify`, `session_id`) | Follow-up photos refine one verdict |
| Claude vision extraction (HEIC, downscaling) | `extraction/`, `models/vlm_client.py` | Backends: anthropic / openrouter / transformers |
| Web-search judgment with forced structured output | `search/agent.py` | Single call + 429 retry; cited sources |
| Deterministic spotted elements + number-line logic | `web/spotting.py` | min-of-line, `0`=10, descending lines |
| Evidence gating (cover ≠ edition) | `web/synthesize.py` | Cover-only capped ≤ 0.4, no value, guidance |
| Value gating by confidence | `web/synthesize.py` | Withheld below `value_confidence_threshold` |
| "What to photograph next" suggestions | `web/synthesize.py` | |
| SQLite history (`/api/history` endpoint) | `store/db.py` | UI rendering lands in K-3 |
| Content-addressed image store | `store/images.py` | sha256-deduped; `BOOKSCOUT_STORE_IMAGES` switch |
| Per-image provenance + analysis log | `web/spotting.py`, `web/synthesize.py` | Full audit per scan |
| Resolution seam (knowledge → rules → online) | `web/resolve.py` | Steps 1–2 stubs until K-2 / S-1 |
| Provider capability layer | `models/provider.py` | Judge routed; extraction routing lands in F-1 |
| Dormant CLI (`bookscout identify/health`) | `cli.py`, `pipeline.py`, `matching/`, `rules/`, `verdict/` | Kept until DP-1 |

## Planned — scheduled, specced, addressable by PR id

| ID | Feature | Phase doc |
|----|---------|-----------|
| F-1 | Extraction through the provider seam + `BOOKSCOUT_PROVIDER` selection | [PHASE-1](PHASE-1-foundations.md) |
| F-2 | Non-blocking handlers + parallel per-image extraction | [PHASE-1](PHASE-1-foundations.md) |
| F-3 | Machine-readable errors (`ok`/`error_kind`) + token-usage capture | [PHASE-1](PHASE-1-foundations.md) |
| F-4 | Content-addressed extraction cache | [PHASE-1](PHASE-1-foundations.md) |
| M-1 | Golden set (labeled ground truth + promote script) | [PHASE-2](PHASE-2-measurement.md) |
| M-2 | Eval harness (offline replay + live) + committed baseline | [PHASE-2](PHASE-2-measurement.md) |
| M-3 | Threshold calibration against ground truth | [PHASE-2](PHASE-2-measurement.md) |
| D-1 | Evidence-aware merge + conflict tracking | [PHASE-3](PHASE-3-deterministic-signals.md) |
| D-2 | Publisher-aware signals (rules engine revival, Random House fix) | [PHASE-3](PHASE-3-deterministic-signals.md) |
| K-1 | Edition-keyed knowledge capture with graded trust | [PHASE-4](PHASE-4-knowledge.md) |
| K-2 | Resolve-before-search (knowledge answers/narrows) | [PHASE-4](PHASE-4-knowledge.md) |
| K-3 | Feedback loop (✓/✗/edit) + history UI | [PHASE-4](PHASE-4-knowledge.md) |
| S-1 | Rules as a resolution step (flag-gated on measured precision) | [PHASE-5](PHASE-5-self-sufficiency.md) |
| S-2 | Image-link junction fix + corpus export (`corpus.jsonl`) | [PHASE-5](PHASE-5-self-sufficiency.md) |
| S-3 | LocalProvider (no-API-key resolution; entry-gated by DP-2) | [PHASE-5](PHASE-5-self-sufficiency.md) |

## Backlog — valuable, not scheduled, no spec yet

| ID | Feature | Why it's valuable | Prereqs | Size guess |
|----|---------|-------------------|---------|------------|
| B-1 | Camera capture in the browser (`getUserMedia`) | Hold the book up instead of photographing + uploading | none | S–M |
| B-2 | Public deployment: auth, server-side secrets, rate limiting (DP-3) | Anyone-but-you usage; key-exposure story changes entirely | Phases 1–4 stable | L |
| B-3 | OpenRouter judge parity (forced structured output instead of JSON-in-prose) | Today the alt provider is materially less reliable (`search/agent.py:_run_openrouter`) | none | S |
| B-4 | Visual similarity / embeddings reference matching | "This copyright page is 97% similar to a verified first" — the archived visions' best surviving idea | S-2 corpus + S-3 learnings | L |
| B-5 | Collection management (track your shelf, totals, insurance export) | Natural next product surface once identification is trusted | K-3 | M–L |
| B-6 | Batch scanning (many books, one session) | Dealer/estate workflow | F-2, stable sessions | M |
| B-7 | Market integration: price alerts, live comps refresh | Values go stale (`value_asof` exists since K-1) | K-1 | M–L |
| B-8 | Mobile app (camera-first) | The natural form factor | B-1 first as the cheap probe | XL |
| B-9 | Condition-aware valuation | Values currently assume "typical condition" (`search/agent.py` system prompt) — condition dominates real prices | golden set with condition labels | L |
| B-10 | Publisher-rule data expansion (beyond the 6 + Random House) | Each sourced era extends rules coverage → more S-1 resolution | D-2 (pattern exists) | S per publisher, ongoing |

## Rejected / superseded (do not build without a decision-log reversal)

| Idea | Where it came from | Why rejected — and what survived |
|------|--------------------|----------------------------------|
| Three-API review panel (Claude + Gemini + GPT ensemble) | [vision docs](../archive/README.md) | Cost/complexity without measured need; the *verification* instinct survived as graded trust (K-1) + golden-set eval (M-2) |
| Cloud-GPU layer decomposition (Qwen-Image-Layered) | vision docs | Unvalidated dependency on rented CUDA; isolated-signal extraction survives as targeted prompts + (maybe) B-4 |
| Local MLX model fleet (72B/235B) as the primary pipeline | vision docs | Hardware-first plan preceded product validation; survives as S-3's measured, gated LocalProvider |
| PostgreSQL + pgvector knowledge graph (now) | vision docs | SQLite suffices at this scale (locked decision); the works→editions→printings *schema insight* survived as edition keying (K-1) |
| Per-scan fine-tuning flywheel (gold/silver/bronze labels) | vision docs | Training pipelines before a working product; survives as the S-2 corpus + corrections table — raw material, no ML commitment |

## Scheduling protocol (backlog → planned)

1. Confirm with the user that the feature should jump the queue (name the phase work it
   displaces or follows).
2. Draft a full PR spec using the template in [README.md](README.md) — grounded in current
   code, with checkpoints/validation/acceptance/reflection. Add it to the phase doc it best
   fits (or a new `PHASE-6+` doc if it opens a new phase).
3. Add a row to **Planned** with its new PR id; move it out of Backlog.
4. Record the decision (and what it displaced) in the ROADMAP decision log.
