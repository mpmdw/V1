# BookScout — Roadmap

> **The single source of truth for where BookScout is going.**
> Consolidated 2026-06-09 from three generations of planning docs — the originals live in
> [`docs/archive/`](docs/archive/README.md) and are **not** to be built from.
>
> **How the planning docs fit together:** this file owns *direction* (north stars, locked
> decisions, §4 invariants), *status* (§8 — the only status table), and *decisions* (§9).
> The per-PR **execution specs** — work breakdowns with checkpoints, validation runbooks,
> reflection protocols, worklogs — live in [`docs/plans/`](docs/plans/README.md), one doc
> per phase, plus a feature catalog ([`docs/plans/FEATURES.md`](docs/plans/FEATURES.md)).
> Tell an agent "work on Phase 2" or "work on feature B-3" and `docs/plans/README.md`
> defines exactly what that means. Project context for agents: [`CLAUDE.md`](CLAUDE.md).

---

## 1. What BookScout is

A working **web app** for identifying rare book first editions from photos:

```
upload photo(s) → Claude vision reads the page(s) → merge across photos/session →
Claude web-search agent judges edition/printing + value → sourced, confidence-scored
verdict, persisted to SQLite
```

Verified end-to-end on real iPhone (HEIC) photos. An earlier CLI/MLX proof-of-concept
(`cli.py`, `pipeline.py`, `matching/`, `rules/`, `verdict/`) still exists and works but is
**dormant** — not wired into the web flow. Its publisher-rules engine returns to the live
path in Phase 3.

### The two north stars (unchanged)

1. **The model call is a swappable blackbox.** Today it's Claude (vision + web search). The
   capability layer (`models/provider.py`) must let a local, search-less model drop in later
   without rewriting the app.
2. **Online search is a means to build the database, not the end state.** The goal is a
   **knowledge DB + deterministic rules** that resolve most library books on their own.
   Online calls bootstrap that data and remain the fallback. Every confident online result
   should durably enrich the DB so future identifications need fewer online calls.

### What this consolidation adds (the third north star)

3. **Measure before you learn.** The original POC had an accuracy target; the web pivot
   dropped it. Every gate in the system (cover cap, value threshold, knowledge promotion)
   currently consumes **model-self-reported confidence that has never been checked against
   ground truth**, and the north-star goal ("cheaper and more self-sufficient over time") has
   no instrumentation. So: a golden set and eval harness land **before** the knowledge DB,
   and every learning feature ships with a no-regression gate and a visible metric.

---

## 2. Settled direction — locked decisions

Carried forward (still valid):

- **Cover-only result:** hedge + hard confidence cap (≤ 0.4), no value, "add the copyright
  page." ✅ shipped (`web/synthesize.py`).
- **Image storage:** ON by default for local use, `BOOKSCOUT_STORE_IMAGES=0` to disable.
  ✅ shipped (PR-3a).
- **Model now:** Anthropic Claude (`ANTHROPIC_API_KEY`) for both vision and web search.
- **Conventions:** type hints everywhere; Pydantic models for data; Result objects over
  exceptions for expected failures; tests named `test_<what>_<condition>_<expected>`;
  `make format && make lint && make test` green before every PR.

New with this consolidation:

- **One plan of record, one execution layer.** Direction/status/decisions live here;
  execution detail lives in `docs/plans/` phase docs **subordinate to this file** (if they
  disagree, this file wins and the phase doc gets fixed). Superseded specs live in
  `docs/archive/` with banners. Any change of direction gets a dated entry in the
  **Decision log** (§9) — never a new parallel spec.
- **Measurement before learning.** No knowledge-DB write path ships before the golden set +
  eval harness exist (Phase 2 gates Phase 4).
- **The edition, not the work, is the unit of knowledge.** The domain's hard problem is
  telling editions of the same work apart. Knowledge rows are keyed by
  `title|author|publisher|year(|country)`, with a work-level index for grouping — never by
  title|author alone.
- **Graded trust for learned facts.** `verified_state ∈ {unverified, recurring,
  user_confirmed}`. Unverified knowledge may only **narrow** a search (passed as context to
  verify); only `recurring` or `user_confirmed` knowledge may **answer** without a search.
  The model's own confidence + citation count is never sufficient to make its output
  authoritative — that would be the system grading its own homework.
- **Deterministic signals must be publisher-aware or hedged.** A heuristic stated as fact
  (today's "lowest number ≠ 1 → later printing") is wrong for known publishers (Random House
  firsts can show a line starting at 2) and anchors the judge. Signals either consult
  per-publisher rules or hedge their wording.
- **Contracts are additive-only.** `/api/identify` response keys and DB schemas never change
  meaning or disappear; new data is new keys/columns/tables (guarded `ALTER TABLE`).
- **The dormant CLI stays functional** until decision point DP-1 (§8). Functionality
  preservation (§4) beats tidiness.
- **Existing thresholds stay put until measured.** `_COVER_CONFIDENCE_CAP = 0.4`,
  `value_confidence_threshold = 0.5`, promotion bar 0.8/2-sources are placeholders to be
  confirmed or tuned by Phase 2 data, not re-litigated per PR.

---

## 3. Current state (shipped)

| Area | Where | Notes |
|------|-------|-------|
| Web app | `src/bookscout/web/app.py`, `web/server.py` (`bookscout-web`) | `POST /api/identify` (multi-photo, sessions), `GET /api/history`, `GET /` upload UI (`web/static/index.html`). |
| Vision | `extraction/extractor.py` → `extract(path)`; `models/vlm_client.py` → `get_vlm_client()` | Backends: `anthropic` (default), `openrouter`, `transformers`; `mlx` raises "not implemented". Downscales to ~1100px for the token rate limit; HEIC via `pillow-heif`. |
| Judge | `search/agent.py` → `run_search(extraction, spotted)` | Single Anthropic Messages call with `tools=[web_search, record_book_judgment]` (forced structured output). Single 429 retry. Providers: `anthropic` (default), `openrouter`. |
| Merge / signals | `web/spotting.py` | `merge_with_provenance` (first-non-empty-wins + provenance map), `spotted_elements`, `is_sufficient`, `has_edition_evidence`, `number_line_signal` (0=10, descending lines). |
| Response synthesis | `web/synthesize.py` → `build_response(...)`, `build_analysis_log(...)` | Evidence gating (cover cap 0.4), value gating by confidence, photo suggestions, full audit block. |
| Resolution seam | `web/resolve.py` → `resolve()` | Cheapest-first: knowledge → rules → online. **Steps 1–2 are stubs**; everything answers online today. |
| Capability layer | `models/provider.py` | `ModelProvider` Protocol + `AnthropicProvider` + `get_provider()`. **Judge goes through it; extraction does not yet** (fixed in F-1). |
| Persistence | `store/db.py`, `store/images.py` | SQLite, JSON-text columns. Tables: `submissions` (+`analysis_json`), `sessions`, `images` (content-addressed photos, sha256-deduped). |
| Config | `config.py` → `settings` | `BOOKSCOUT_*` prefix; `ANTHROPIC_API_KEY`/`OPENROUTER_API_KEY` aliases. |
| Tests | `tests/` (87 collected) | Offline, monkeypatched; isolated SQLite via `db_path=tmp_path/...`. |
| Dormant CLI | `cli.py`, `pipeline.py`, `matching/`, `rules/`, `verdict/`, `scripts/evaluate.py` | Works (`bookscout identify`), not wired to the web path. `rules/engine.py` + `data/publishers.json` are the Phase 3 reuse candidates. |

Shipped PRs: PR-1 evidence gating (`df8ba87`) · PR-2 capability layer + resolve seam ·
PR-3a image store · PR-3b provenance + analysis_log (`0bbf51a`) · Phase 0 consolidation
(incl. the execution-spec layer in `docs/plans/`).

---

## 4. Functionality preservation — the invariants

Every PR keeps all of this working. This list is the regression contract; if a PR must
change one of these, that's a decision-log entry, not a silent edit.

**HTTP contract (`POST /api/identify`)** — existing keys never change meaning or vanish:
`sufficient_evidence`, `spotted_elements[]`, `identification{title, author, publisher, year,
edition_guess, printing_guess, is_first_edition, confidence}`, `value_estimate{low, high,
currency, basis}|null`, `explanation`, `sources[]`, `caveats[]`, `suggestions[]`,
`session_id`, `analysis_log{images, field_provenance, signals, agent, resolution_path,
timing_ms}`, `resolution_path`, `images_analyzed`, `images_uploaded`, `images_added`,
`is_followup`, `id`. Errors degrade to a usable JSON body, never a bare 500.

**Behaviors:** multi-photo upload; sessions (follow-up photos refine one verdict);
`GET /api/history`; HEIC support + downscaling; 429 retry; evidence gating (cover-only ⇒
confidence ≤ 0.4, no edition claim, no value); value withheld below
`value_confidence_threshold`; "what to photograph next" suggestions; number-line logic
(minimum-of-line, `0`=10, descending lines); BCE indicators; cited sources; content-addressed
image storage with `BOOKSCOUT_STORE_IMAGES` off-switch; per-field provenance in
`analysis_log`.

**Interfaces:** all `BOOKSCOUT_*` env vars keep working; `bookscout-web` entry point;
dormant CLI (`bookscout health`, `bookscout identify`) keeps functioning until DP-1; the
offline test suite passes.

---

## 5. Agent playbook — how to execute a PR in this repo

The full operating procedure (PR execution loop, checkpoints, reflection questions, worklog
template, abort protocol, environment notes) is in
[`docs/plans/README.md`](docs/plans/README.md) — **read it first**. The essentials:

1. **Branch** off `main` per PR (e.g. `git checkout -b f1-provider-wiring`).
2. **Build only that PR's scope** as specced in its phase doc. Don't pull later phases
   forward.
3. **Tests live in `tests/`**, offline (no network): `monkeypatch` providers/settings,
   thread `db_path=tmp_path/...` through store functions.
4. **DB changes are additive only:** `CREATE TABLE IF NOT EXISTS`; guarded `ALTER TABLE`.
5. **Reuse, don't fork:** delegate to `extract()`, `run_search()`, `get_provider()`,
   `merge_with_provenance()`, `build_response()` rather than reimplementing.
6. **Run the gate:** `make format && make lint && make test` (+ `make eval-offline` once
   M-2 lands).
7. **Record:** update §8's status table, append the phase-doc worklog entry, add decision-
   log entries for any judgment call.
8. **Definition of done:** acceptance criteria checked; tests green; §4 invariants intact;
   contract changes additive only; status + worklog updated; live smoke when the request
   path was touched.

**Run the app locally:** `ANTHROPIC_API_KEY=sk-ant-… bookscout-web` →
`http://127.0.0.1:8000`. Full run notes: [`WEB_BETA.md`](WEB_BETA.md).

---

## 6. The phased plan (index — full specs in `docs/plans/`)

```
Phase 0  Consolidation            ✅ one plan, archived specs, clean repo, execution-spec layer
Phase 1  Foundations              F-1 provider wiring · F-2 event loop + parallel extract
                                  F-3 honest errors + token usage · F-4 extraction cache
Phase 2  Measurement              M-1 golden set · M-2 eval harness + baseline · M-3 calibration
Phase 3  Deterministic signals    D-1 evidence-aware merge + conflicts · D-2 publisher rules revival
Phase 4  Knowledge                K-1 edition-keyed capture · K-2 resolve-before-search · K-3 feedback loop
Phase 5  Self-sufficiency         S-1 rules as resolution · S-2 image links + corpus export · S-3 local provider
```

Rationale for the order: Phase 1 fixes the seams everything else builds on (cheap now,
expensive later). Phase 2 builds the keel — without it, Phases 3–5 can't be judged. Phase 3
improves what the system asserts deterministically (and what the judge gets told). Phase 4
is the old PR-4/PR-5 learning loop, redesigned to graded trust and edition keys. Phase 5 is
the payoff. **Old plan mapping:** PR-4 → K-1+K-2 · PR-5 → K-3 · PR-6 → S-3.

| Phase | Doc | Mission (one line) | Entry gate | Exit gate |
|-------|-----|--------------------|------------|-----------|
| 0 | *(done — this repo state)* | One authoritative plan; superseded specs archived; repo clean | — | ✅ 87 tests green, no functional change |
| 1 | [`PHASE-1-foundations.md`](docs/plans/PHASE-1-foundations.md) | Make the seams honest: provider-routed vision, non-blocking handlers, visible errors/cost, extraction cache — zero behavior change | main green | All 4 merged; live scan identical but faster, with usage + cache visible; latency/cost numbers logged |
| 2 | [`PHASE-2-measurement.md`](docs/plans/PHASE-2-measurement.md) | Ground truth + numbers: golden set, offline-replay + live eval, committed baseline, calibrated thresholds | stored photos exist; (for live) F-3 preferred | Baseline + calibration committed under `docs/metrics/`; `eval-offline` joins the PR gate; **gates Phase 4** |
| 3 | [`PHASE-3-deterministic-signals.md`](docs/plans/PHASE-3-deterministic-signals.md) | Evidence beats arrival order (merge v2 + conflicts); publisher-aware signals via the revived rules engine (Random House fix) | M-2 baseline exists | Eval ≥ baseline; copyright page demonstrably overrides cover; no false deterministic assertions; **DP-1**: CLI keep/retire decided with user |
| 4 | [`PHASE-4-knowledge.md`](docs/plans/PHASE-4-knowledge.md) | Edition-keyed knowledge with graded trust: capture → serve-before-search → feedback loop + history UI | **hard gate:** M-2+M-3 done; D-1 merged | Three-scan ladder works (online → assisted → knowledge); live eval shows path shift at no accuracy cost; corrections queryable |
| 5 | [`PHASE-5-self-sufficiency.md`](docs/plans/PHASE-5-self-sufficiency.md) | Rules that answer (flag-gated on measured precision), durable image-link corpus, LocalProvider behind **DP-2** data-set thresholds | Phase-4 exit eval exists | Metrics tell the whole story; LocalProvider ships or is deliberately paused **with data** |

Decision points: **DP-1** (after D-2) — dormant CLI keep/retire, user decides.
**DP-2** (before S-3) — numeric entry criteria for LocalProvider, set from measured data,
user agrees. **DP-3** (unscheduled) — public deployment/auth; out of scope until someone
wants hosting.

---

## 7. Cross-cutting risks

- **Anthropic 30k input-tokens/min rate limit.** Mitigated today by image downscaling +
  single-call search + 429 retry; F-2's parallel extraction is bounded
  (`extract_concurrency=2`) for this reason; F-4 and K-2 reduce call volume structurally.
- **Knowledge poisoning.** The graded-trust ladder (K-1/K-2) exists because model confidence
  + citation count is self-grading; unverified facts never answer alone, conflicts demote,
  user confirmations lock. Watch the `corrections` table for systematic errors.
- **Golden set too small / unrepresentative.** 20 cases make metrics directional, not
  statistical. Grow it every phase (the promote script makes this cheap); never tune a
  threshold on a handful of cases without saying so in the decision log.
- **Model drift.** Behavior (especially confidence calibration) shifts across model
  versions. Rule: any change to `model_id` / `anthropic_search_model` triggers a live eval
  run and a decision-log entry comparing baselines.
- **Provider parity.** The OpenRouter judge path parses JSON from prose while Anthropic uses
  a forced tool call — materially different reliability. Treat OpenRouter as best-effort;
  fixing it is catalogued as feature B-3.
- **Spec rot.** Execution specs cite line numbers that move. The execution loop's step 1
  (orient) requires re-verifying cited code before building; stale specs get fixed in the
  same PR and noted in the worklog.
- **SQLite under concurrency.** Fine for single-user local use. Multi-user hosting is DP-3
  territory (auth, rate limiting, WAL/Postgres) — explicitly out of scope now.

## 8. Build order & status

| Phase | PR | What | Status |
|-------|----|------|--------|
| — | PR-1 | Evidence gating + `image_type` | ✅ done (`df8ba87`) |
| — | PR-2 | Capability layer + `resolve()` seam | ✅ done |
| — | PR-3a | Content-addressed image store | ✅ done |
| — | PR-3b | Per-image provenance + `analysis_log` | ✅ done (`0bbf51a`) |
| 0 | — | Consolidation & repo hygiene | ✅ done |
| 0 | — | Execution-spec layer (`docs/plans/` + feature catalog) | ✅ done |
| 1 | F-1 | Extraction through provider + selection | next |
| 1 | F-2 | Event loop + parallel extraction | |
| 1 | F-3 | Honest errors + token usage | |
| 1 | F-4 | Extraction cache | |
| 2 | M-1 | Golden set | can start parallel to Phase 1 |
| 2 | M-2 | Eval harness + baseline | |
| 2 | M-3 | Calibration pass | |
| 3 | D-1 | Evidence-aware merge + conflicts | |
| 3 | D-2 | Publisher rules revival (signals) | then DP-1: CLI keep/retire |
| 4 | K-1 | Edition-keyed knowledge capture | |
| 4 | K-2 | Resolve-before-search (graded) | |
| 4 | K-3 | Feedback loop + history UI | |
| 5 | S-1 | Rules as resolution (flag-gated) | |
| 5 | S-2 | Image links + corpus export | |
| 5 | S-3 | LocalProvider | entry gated by DP-2 |

Recommended order: F-1 → F-2 → F-3 → F-4 and M-1 → M-2 → M-3 (interleavable) → D-1 → D-2 →
K-1 → K-2 → K-3 → S-1/S-2 → S-3. Dependencies are stated per PR in the phase docs; don't
start a PR whose dependencies aren't merged.

## 9. Decision log

> Append-only. Future direction changes get a dated entry here — not a new spec document.

- **2026-06-09 — Consolidation.** Three plan generations (vision, CLI POC, web roadmap)
  merged into this document; superseded specs archived under `docs/archive/` with banners.
  Rationale: the most authoritative-looking doc described a system that didn't exist, which
  is hazardous for agent-driven development.
- **2026-06-09 — Measurement before learning.** Golden set + eval harness (Phase 2) gate the
  knowledge DB (Phase 4). Rationale: every gate consumes uncalibrated self-reported
  confidence; "cheaper over time" had no instrumentation.
- **2026-06-09 — Edition-keyed knowledge.** `edition_key` replaces the planned work-level
  `work_key` as the unit of knowledge (work_key kept as an index). Rationale: edition
  disambiguation *is* the product.
- **2026-06-09 — Graded trust.** `unverified → recurring → user_confirmed`; unverified facts
  may narrow but never answer. Rationale: confidence + citation count is self-grading.
- **2026-06-09 — Deterministic signals must be publisher-aware or hedged.** Driven by the
  Random House number-line counterexample.
- **2026-06-09 — CLI path retained, dormant.** Functionality preservation; retire/keep
  decision deferred to DP-1 (after D-2).
- **2026-06-09 — Existing thresholds frozen until M-3.** 0.4 cap / 0.5 value gate / 0.8
  promotion bar are placeholders pending calibration data.
- **2026-06-09 — Execution-spec layer added.** Per-PR detail moved from this file into
  `docs/plans/PHASE-*.md` (work breakdowns with checkpoints, validation runbooks, mandatory
  reflection + worklogs) plus `docs/plans/FEATURES.md` (shipped/planned/backlog/rejected
  catalog with stable IDs). This file keeps direction, invariants, status, decisions; §6 is
  now an index. Rationale: agent-addressable units ("work on Phase N" / "work on feature X")
  with checkpoints and reflection built into the process — without recreating parallel
  competing specs (phase docs are explicitly subordinate).
- **2026-06-09 — RuleType → StrEnum** (`f808be8`). Forced by ruff 0.15's UP042 on the
  dormant path; behavior unchanged, gate restored to green.
