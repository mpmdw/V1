# BookScout — Roadmap

> **The single source of truth for where BookScout is going and how to build it.**
> Consolidated 2026-06-09 from three generations of planning docs — the originals live in
> [`docs/archive/`](docs/archive/README.md) and are **not** to be built from. Written for
> **agent-driven, one-PR-at-a-time execution**: every step is a discrete PR with files,
> grounded implementation notes, tests, and explicit acceptance criteria. Project context and
> conventions for agents are in [`CLAUDE.md`](CLAUDE.md).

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

- **One plan document.** This file. Superseded specs live in `docs/archive/` with banners;
  any future change of direction gets a dated entry in the **Decision log** (§9) instead of a
  new parallel spec.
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
(this change).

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

1. **Branch** off `main`, e.g. `git checkout -b f1-provider-wiring`. (Merge any
   pending-review predecessor first; PRs below are ordered to avoid overlap.)
2. **Build only that PR's scope.** Don't pull later phases forward.
3. **Tests live in `tests/`**, offline (no network): `monkeypatch` providers/settings, thread
   `db_path=tmp_path/...` through store functions (see `tests/test_store.py`,
   `tests/test_search_agent.py` for patterns).
4. **DB changes are additive only:** `CREATE TABLE IF NOT EXISTS` in `init_db()`; new columns
   via guarded `ALTER TABLE` (ignore "duplicate column"). Never break existing rows.
5. **Reuse, don't fork:** delegate to `extract()`, `run_search()`, `get_provider()`,
   `merge_with_provenance()`, `build_response()` rather than reimplementing.
6. **Run the gate:** `make format && make lint && make test`. Once M-2 lands, also
   `make eval-offline` — golden-set replay must not regress (it's part of the definition of
   done from that point on).
7. **Update §8's status table** and, if the PR made a judgment call the plan didn't dictate,
   add a dated line to the **Decision log** (§9).
8. **Definition of done:** acceptance criteria checked; tests green; §4 invariants intact;
   response contract unchanged unless the PR explicitly says (additive); status table
   updated; live smoke when the request path was touched.

**Run the app locally:** `ANTHROPIC_API_KEY=sk-ant-… bookscout-web` →
`http://127.0.0.1:8000`. Full run notes: [`WEB_BETA.md`](WEB_BETA.md).

---

## 6. The phased plan

```
Phase 0  Consolidation            ✅ this change — one plan, archived specs, clean repo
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

---

### Phase 0 — Consolidation & repo hygiene  ✅ *(this change)*

One authoritative plan; superseded specs archived with banners
(`docs/archive/README.md` indexes them); root folder reduced to a pointer README + the repo;
`pyproject.toml` description updated from CLI-era language; README/CLAUDE/WEB_BETA aligned.
No functional code changed; the 87-test suite still passes.

---

### Phase 1 — Foundations: make the seams honest

#### PR F-1 — Route extraction through the provider; real provider selection

- **Goal / why:** The capability layer is the project's #1 locked decision, but
  `web/app.py:97` still calls `extract(tmp_path)` directly — `ModelProvider.extract` is dead
  code on the live path, so a future `LocalProvider` would swap the judge but not vision.
  Wire the seam for real and add the selection hook. Behavior-identical today.
- **Depends on:** none.
- **Files:** modify `src/bookscout/web/app.py` (use `get_provider().extract(...)`; drop the
  direct `extract` import), `src/bookscout/models/provider.py` (`get_provider()` reads a new
  `settings.provider`), `src/bookscout/config.py` (`provider: str = "anthropic"`); extend
  `tests/test_provider.py`.
- **Implementation notes:**
  - `get_provider()` keeps its singleton style but selects on `settings.provider`; unknown
    value → raise a clear error at startup, not mid-request. Only `"anthropic"` exists today.
  - Keep `AnthropicProvider.capabilities` deriving `supports_web_search` from
    `settings.search_provider` (that *is* its config); the point of this PR is the call path
    and the selection hook, not capability plumbing.
  - `web/app.py` should end up with **no** imports from `bookscout.extraction` /
    `bookscout.search` for the request path (the `BookExtraction` schema import stays).
- **Tests:** fake provider injected via `monkeypatch` → `/api/identify` uses its `extract`
  (count calls); `settings.provider="bogus"` → clear error; existing provider tests pass.
- **Acceptance criteria:**
  - [ ] Live request path reaches vision **and** judge only through `ModelProvider`.
  - [ ] `BOOKSCOUT_PROVIDER` selects the provider; default unchanged.
  - [ ] `/api/identify` JSON byte-identical for the same inputs.
- **Verification:** `make test`; live smoke — one HEIC copyright page → identical verdict.

#### PR F-2 — Stop blocking the event loop; parallelize per-image extraction

- **Goal / why:** `_identify` is `async def` but every call inside it is synchronous blocking
  I/O — per-image vision calls (`web/app.py:89–111`, serial) and the judge call
  (`web/app.py:153`), whose 429 retry sleeps up to 20s (`search/agent.py:246–267`). Sync
  work inside `async def` runs **on the event loop**: one scan freezes the whole server
  (other users, `/api/history`, everything) for 30–90s. Also, N photos cost N×latency
  instead of ~1×.
- **Depends on:** F-1 (extraction goes through the provider, so there's one choke point to
  make async-safe).
- **Files:** modify `src/bookscout/web/app.py`; modify `src/bookscout/config.py`
  (`extract_concurrency: int = 2`); new `tests/test_app_concurrency.py`.
- **Implementation notes:**
  - Wrap blocking calls with `anyio.to_thread.run_sync` (anyio ships with Starlette — no new
    dependency): provider `.extract` per image, and `.judge` via `resolve(...)`.
  - Run per-image extractions concurrently with a `CapacityLimiter(settings.
    extract_concurrency)` — bounded because parallel vision calls share the Anthropic
    30k-input-tokens/minute budget. Default 2 is deliberate; it's a knob.
  - **Order stability is load-bearing:** `field_provenance` indices, `image_types_seen`
    order, and session-seed position all assume upload order. Collect results into a
    pre-sized list by index (don't append in completion order). The seed stays index 0.
  - The 429 `time.sleep` retry becomes harmless once it runs in a worker thread — leave
    `_anthropic_post` as is.
  - Keep `await f.read()` upfront (it already is) so file handles don't cross threads.
- **Tests:** fake provider whose `extract` sleeps 0.2s → 3 photos complete in < 0.5s
  (parallel) with provenance indices matching upload order; a slow fake `judge` (0.5s) does
  not block a concurrent `/api/history` request (two threads against `TestClient`).
- **Acceptance criteria:**
  - [ ] No synchronous network call or sleep executes on the event loop in the identify path.
  - [ ] Multi-photo extraction wall time ≈ slowest photo, not the sum.
  - [ ] Provenance/`image_types_seen`/session behavior byte-identical for the same inputs.
- **Verification:** `make test`; live smoke — 3-photo upload noticeably faster; history
  endpoint responds while a scan is in flight.

#### PR F-3 — Honest errors + token-usage capture

- **Goal / why:** Two observability gaps. (1) Every failure returns HTTP 200 with prose
  caveats — fine for the UI, invisible to anything programmatic; `init_db()` failure at
  import is silently swallowed (`web/app.py:35–38`). (2) The north star is "cheaper over
  time" but nothing records what a scan costs. Anthropic responses carry a `usage` block —
  capture it.
- **Depends on:** none (pairs naturally after F-1/F-2).
- **Files:** modify `src/bookscout/extraction/schemas.py` + `search/schemas.py` (additive
  `usage: dict | None`), `models/vlm_client.py` + `search/agent.py` (lift `usage` from API
  responses), `web/synthesize.py` (`analysis_log.agent.usage` totals), `web/app.py`
  (top-level `ok: bool` + `error_kind: str | null`, additive; `logging.warning` on init
  failure); extend `tests/test_analysis_log.py`, `tests/test_session_http.py`.
- **Implementation notes:**
  - `error_kind ∈ {none, extraction_failed, search_unavailable, rate_limited, server_error}`
    — coarse, machine-readable, derived from what `build_response` already distinguishes.
  - Sum usage across per-image extraction calls + the judge call:
    `{vision_input_tokens, vision_output_tokens, search_input_tokens, search_output_tokens}`.
    Store tokens, not dollars — price math belongs in the eval scripts with a rates config,
    so price changes don't rot the DB.
  - Keep degrade-to-JSON exactly as is; `ok=false` rides along.
- **Tests:** fake API responses with `usage` → totals appear in `analysis_log` and persist in
  `analysis_json`; degraded paths set `ok=false` + the right `error_kind`; happy path
  `ok=true, error_kind=null`.
- **Acceptance criteria:**
  - [ ] Every scan records token usage per stage in `analysis_log` (and thus the DB).
  - [ ] Programmatic clients can detect failure without parsing prose.
  - [ ] Contract additive; UI unaffected.
- **Verification:** `make test`; live smoke — `analysis_log.agent.usage` populated.

#### PR F-4 — Extraction cache (content-addressed, like the image store)

- **Goal / why:** The image store already computes sha256 and dedupes bytes — but
  re-uploading the same photo re-pays the vision call every time. A `sha256 → extraction`
  cache is nearly free, cuts cost and latency for the common "re-scan the same book" flow,
  and eases the rate limit.
- **Depends on:** F-1 (cache sits inside/around the provider extract call path).
- **Files:** new table in `src/bookscout/store/db.py`
  (`extraction_cache(sha256, model_id, prompt_version, extraction_json, created_at)` with a
  composite uniqueness on the three key columns); modify `src/bookscout/extraction/prompts.py`
  (add `PROMPT_VERSION = 1`, bump on any prompt change), `web/app.py` (consult cache before
  extract; record `cache_hit` per image in `analysis_log.images[]`), `config.py`
  (`extraction_cache: bool = True`); new `tests/test_extraction_cache.py`.
- **Implementation notes:** key on `(sha256, model_id, prompt_version)` so model swaps and
  prompt edits invalidate naturally. Never cache failed extractions. Works even when
  `store_images=False` (the cache stores text, not pixels) — compute the hash regardless.
- **Tests:** second identical upload performs zero extract calls and returns the same
  response shape with `cache_hit: true`; cache disabled → extract called both times; prompt
  version bump → miss.
- **Acceptance criteria:**
  - [ ] Identical re-upload costs no vision tokens (visible via F-3 usage).
  - [ ] `BOOKSCOUT_EXTRACTION_CACHE=0` restores today's behavior exactly.
- **Verification:** `make test`; live smoke — upload same photo twice, second is instant.

---

### Phase 2 — Measurement: the missing keel

#### PR M-1 — Golden set: labeled ground truth for the live path

- **Goal / why:** The POC had a falsifiable target (>80% on labeled images); the web pivot
  dropped it, and the only validation since is one anecdote. Every later phase (publisher
  rules, knowledge, local provider) needs a fixed set of labeled cases to be judged against.
- **Depends on:** none (can run in parallel with Phase 1).
- **Files:** new `data/golden/manifest.json` + `data/golden/images/` (gitignored — personal
  shelf photos; the manifest is tracked); new `src/bookscout/evalsets.py` (Pydantic schema +
  loader); new `scripts/promote_to_golden.py`; modify `.gitignore`; new
  `tests/test_evalsets.py`.
- **Implementation notes:**
  - Case schema: `id`, `images: [{path, expected_image_type}]`, `expected: {title, author,
    publisher, year, is_first_edition: bool|null, first_printing: bool|null}`,
    `evidence_class: "cover_only"|"copyright_present"`, `truth_source` (where the label came
    from — dealer listing, bibliography, owned copy), `notes`.
  - **Seed ≥ 20 cases** from the user's shelf via the app itself: `promote_to_golden.py`
    copies a stored submission's images (already in `data/images/` from PR-3a) plus its
    fields into a case skeleton for hand-correction. Composition floor: ≥3 cover-only (tests
    the gate), ≥2 known later printings, ≥2 BCE copies, ≥1 limitation page.
  - Value labels are optional hints, not assertions (market values drift; the eval treats
    value as directional only).
- **Tests:** schema round-trips; loader rejects malformed cases; promote script builds a
  valid skeleton from a fixture DB.
- **Acceptance criteria:**
  - [ ] `load_golden()` returns ≥ 20 validated cases spanning the composition floor.
  - [ ] Adding a case is documented (one paragraph in the manifest header) and takes minutes.
- **Verification:** `make test`; run the promote script against the real local DB once.

#### PR M-2 — Eval harness + baseline report

- **Goal / why:** Turn the golden set into a number. Two modes: **offline replay** (recorded
  API responses; regression-tests the deterministic layers for free in CI) and **live**
  (real APIs; measures the whole system, costs money, run at phase boundaries).
- **Depends on:** M-1; F-3 (token usage → cost reporting). `scripts/evaluate.py` stays
  CLI-era; this is a new script.
- **Files:** new `scripts/evaluate_web.py`; new `data/golden/recordings/` (tracked — JSON
  text); new `docs/metrics/` (reports live here); modify `Makefile` (`eval-offline`,
  `eval-live` targets); new `tests/test_evaluate_web.py` (smoke on fixtures).
- **Implementation notes:**
  - Drive the **live components**, not HTTP: per case, run extraction (or load recording) →
    `merge_with_provenance` → `spotted_elements` → `resolve()` → `build_response`, then
    compare to `expected`.
  - **Record/replay:** first `--live` run writes each case's per-image `ExtractionResult`
    and `SearchJudgment` JSON under `recordings/<case>/`; `--offline` replays them through
    the deterministic layers. Offline replay is what `make eval-offline` runs in the PR gate
    — it catches regressions in merge/gating/synthesis without network or cost.
  - Report per run: field accuracy (title/author/publisher/year, normalized compare), verdict
    accuracy (`is_first_edition`, `first_printing`), **gating correctness** (every
    `cover_only` case must show confidence ≤ 0.4 and null edition claims — this is the §4
    invariant, now executable), **calibration table** (confidence buckets vs correctness),
    resolution-path distribution, total tokens + est. cost (rates in a small config dict in
    the script). Write `docs/metrics/eval-YYYY-MM-DD.md`.
- **Tests:** harness runs on 2 fixture cases offline; report contains the expected sections;
  a gating violation is reported as a failure.
- **Acceptance criteria:**
  - [ ] `make eval-offline` runs green from a fresh checkout (recordings committed).
  - [ ] One `--live` baseline run committed as `docs/metrics/baseline-2026-MM-DD.md`.
  - [ ] Playbook (§5) updated: `eval-offline` joins the PR gate from this PR onward.
- **Verification:** baseline report reviewed; numbers quoted in §9 decision log.

#### PR M-3 — Calibration pass: thresholds earn their values

- **Goal / why:** `_COVER_CONFIDENCE_CAP = 0.4` (`web/synthesize.py:14`),
  `value_confidence_threshold = 0.5`, and the planned 0.8 promotion bar are guesses. The
  baseline's calibration table either confirms them or moves them — either way they stop
  being vibes. Also reconciles `_parse_confidence`'s word-mapping (`search/agent.py:90–104`)
  against observed model behavior.
- **Depends on:** M-2.
- **Files:** possibly modify `config.py` defaults; new `docs/metrics/calibration-notes.md`;
  decision-log entries.
- **Implementation notes:** small PR by design — analysis plus at most a few constant
  changes. If confidence is systematically miscalibrated (e.g. 0.9 self-report ≈ 70%
  correct), record the mapping; Phase 4's promotion bar consumes the *calibrated* notion.
- **Acceptance criteria:**
  - [ ] Each threshold either confirmed (with data cited) or changed (with before/after eval
        numbers). No silent values remain.
- **Verification:** `make eval-offline` unchanged or improved; decision log updated.

---

### Phase 3 — Deterministic intelligence

#### PR D-1 — Evidence-aware merge + conflict tracking

- **Goal / why:** The merge is first-non-empty-wins with the session seed prepended
  (`web/spotting.py:50–56`, `web/app.py:139`) — so the **earliest** reading of a field
  permanently beats every later one, and disagreements between photos vanish silently. That
  inverts the product's flagship flow: the copyright page you were told to add can never
  override a publisher misread from the cover. Prefer evidence, record conflicts.
- **Depends on:** M-2 (the eval proves this doesn't regress; ideally it shows improvement).
- **Files:** modify `src/bookscout/web/spotting.py` (merge v2), `web/app.py` (pass richer
  session state), `store/db.py` (sessions get additive `field_sources` in their JSON — no
  schema change), `web/synthesize.py` (conflict caveat + `analysis_log.conflicts`); extend
  `tests/test_spotting.py`, `tests/test_sessions.py`.
- **Implementation notes:**
  - Field→tier preference: edition fields (`edition_statement`, `printing_statement`,
    `number_line`, `number_line_first_digit`, `limitation_statement`) prefer values from
    extractions whose `image_type ∈ EDITION_EVIDENCE_TYPES`; `title`/`author` prefer
    `title_page` over `cover`; `publisher`/`year` prefer copyright/title page over cover.
    Within the same tier, first-non-empty (today's behavior) breaks ties — so single-photo
    behavior is unchanged.
  - Conflicts: when two non-empty values for one field differ after normalization, record
    `{field, kept, kept_from, discarded: [{value, from}]}` in the merge result; surface in
    `analysis_log.conflicts` (additive) and add a caveat when an **edition field** conflicted.
  - Session seed: persist per-field source image-types alongside the merged extraction in
    the session JSON (additive key `field_sources`); a legacy session without it is treated
    as lowest tier (so a new copyright page can override it — the desired fix). The seed no
    longer auto-wins by position.
  - `merge_extractions` wrapper stays for back-compat.
- **Tests:** copyright-page publisher beats cover publisher **regardless of upload order**;
  follow-up copyright page overrides a seeded cover field; conflicting titles recorded +
  caveat present for edition-field conflicts only; legacy session JSON still loads; existing
  merge tests updated deliberately (ordering semantics changed for cross-tier cases only).
- **Acceptance criteria:**
  - [ ] "Add the copyright page" upgrades fields instead of losing to the seed.
  - [ ] Conflicts visible in `analysis_log`; zero behavior change for single-photo scans.
  - [ ] `make eval-offline` ≥ baseline.
- **Verification:** live smoke — cover first, then copyright page with a differing publisher;
  merged result uses the copyright page's value and logs the conflict.

#### PR D-2 — Publisher-aware signals: revive the rules engine

- **Goal / why:** The founding insight — first-edition identification is rule-based **per
  publisher per era** — is currently represented by one publisher-blind heuristic asserted
  authoritatively (`number_line_signal`, `web/spotting.py:104–116`: "lowest number ≠ 1 →
  later printing"). That's famously wrong for Random House (firsts can show a line starting
  at 2 alongside "First Edition") and the note anchors the judge via the prompt. The dormant
  `rules/engine.py` already evaluates per-publisher era rules against the same
  `BookExtraction` — bring it into the live path **as signals, not verdicts**.
- **Depends on:** D-1 (signals consume the conflict-aware merge); M-2 (eval gate).
- **Files:** new `src/bookscout/web/signals.py` (publisher resolution + rule outcomes);
  modify `web/spotting.py` (`number_line_signal` gains an optional publisher-rule context;
  hedged wording when publisher unknown), `data/publishers.json` (add Random House + era
  rules; extend others as sourced), `search/agent.py` (no change needed — spotted elements
  already flow into the prompt); extend `tests/test_spotting.py`, new
  `tests/test_signals.py`.
- **Implementation notes:**
  - Publisher resolution: reuse the alias logic from `matching/matcher.py` (or lift the
    small alias-resolution piece into `signals.py`) — extraction's `publisher` string →
    `publisher_id` via `data/publishers.json` aliases; fuzzy threshold conservative.
  - When a known publisher+era rule defines the first-printing line (e.g. starts-with-2),
    apply it; rule outcomes (`RuleResult`) join `spotted_elements` with their explanations.
  - When the publisher is unknown/unresolved, the number-line note **hedges**: "for most
    publishers a line missing 1 indicates a later printing; some (e.g. Random House) differ —
    publisher-specific check not available."
  - Explicitly **not** a resolution step — rules don't answer scans yet (that's S-1, gated
    on measured precision). This PR only improves what the system asserts and what the judge
    reads.
- **Tests:** RH `"2 3 4 5"` + `edition_statement="First Edition"` + publisher resolving to
  Random House → no "later printing" assertion, rule outcome present; unknown publisher →
  hedged note; Gnome/Putnam-era rules still evaluate as in the CLI tests.
- **Acceptance criteria:**
  - [ ] No deterministic note asserts something false for a publisher in
        `data/publishers.json`.
  - [ ] Rule outcomes appear in `spotted_elements` (and therefore the judge prompt and UI).
  - [ ] `make eval-offline` ≥ baseline.
- **Verification:** live smoke with a Random House first (or fixture): the verdict no longer
  fights a wrong deterministic anchor.

> **Decision point DP-1 (after D-2):** with `rules/` + `data/` live again, decide whether
> `matching/`, `verdict/`, `pipeline.py`, `cli.py` stay (functional, dormant) or are retired.
> Until decided, they stay green. Record in the decision log.

---

### Phase 4 — Knowledge: learn without grading your own homework

#### PR K-1 — Edition-keyed knowledge capture with graded trust

- **Goal / why:** Turn confident online results into durable facts — without the two flaws
  of the original PR-4 design: (1) *work-level keying* (`title|author`) collapses the exact
  distinction this product exists to make; (2) *self-graded promotion* (model confidence +
  model-claimed citations) lets one confident-but-wrong run poison the DB and then
  short-circuit future research.
- **Depends on:** M-2/M-3 (calibrated bar, eval gate), D-1 (cleaner merged input). Captures
  begin immediately; serving begins in K-2.
- **Files:** modify `src/bookscout/store/db.py` (`knowledge` table + helpers); new
  `src/bookscout/knowledge/__init__.py`, `knowledge/store.py` (`promote()`, `lookup()`,
  `edition_key()/work_key()` normalizers); modify `web/resolve.py` (call `promote()` after
  each online judgment), `config.py` (`knowledge_promote_confidence=0.8`,
  `knowledge_min_sources=2`, `knowledge_value_stale_days=180` — M-3 may have adjusted the
  first); new `tests/test_knowledge.py`.
- **Implementation notes:**
  - Table: `knowledge(id INTEGER PK, edition_key TEXT UNIQUE, work_key TEXT (indexed),
    title, author, publisher, year, country, first_edition_points TEXT, is_first_edition
    INTEGER|NULL, value_low, value_high, value_currency, value_basis, value_asof,
    confidence REAL, evidence_count INTEGER, verified_state TEXT CHECK IN
    ('unverified','recurring','user_confirmed'), source_urls TEXT, first_submission_id,
    last_submission_id, created_at, updated_at)`.
  - `edition_key = norm(title)|norm(author)|norm(publisher)|year` (+`|country` when known;
    a missing segment is a literal `?` so keys stay aligned). `work_key =
    norm(title)|norm(author)`.
  - `promote(judgment, merged, submission_id)`: write/update only when
    `confidence ≥ bar` **and** `len(sources) ≥ min`. New rows start `unverified`.
    **Recurrence promotion:** a qualifying judgment for an existing `edition_key` with the
    *same* `is_first_edition` verdict from a **different submission** increments
    `evidence_count` and promotes `unverified → recurring`. A *conflicting* verdict on an
    `unverified` row resets it (keep the newer, `evidence_count=1`) and logs a warning; a
    conflict against `recurring` demotes to `unverified` (disagreement means we don't know).
    **Never** modify a `user_confirmed` row from model output.
  - The bar uses M-3's *calibrated* confidence interpretation, not the raw number, if M-3
    found miscalibration.
- **Tests:** below-bar not written; at-bar written `unverified`; same verdict from second
  submission → `recurring`; conflicting verdict demotes; `user_confirmed` never clobbered;
  key normalization (case/punctuation/missing-segment) stable.
- **Acceptance criteria:**
  - [ ] Confident judgments land keyed by **edition**, flagged `unverified`.
  - [ ] No row reaches `recurring` from a single scan; none reaches `user_confirmed` without
        a human.
  - [ ] Zero behavior change for responses (capture only).
- **Verification:** `make test`; live smoke — identify a book, inspect the `knowledge` row.

#### PR K-2 — Resolve-before-search with graded trust

- **Goal / why:** Fill `resolve()` step 1 (`web/resolve.py:25–28`) so known books stop
  paying for research — while unverified knowledge can only *assist*, never *answer*.
- **Depends on:** K-1.
- **Files:** modify `src/bookscout/web/resolve.py` (knowledge lookup + path values),
  `knowledge/store.py` (`lookup()` + a `KnowledgeHit → SearchJudgment` adapter),
  `search/agent.py` (`_build_user_prompt` accepts optional prior-knowledge context),
  `web/synthesize.py` (no change expected — adapter returns the same shape); extend
  `tests/test_knowledge.py`, `tests/test_search_agent.py`.
- **Implementation notes:**
  - Lookup: exact `edition_key` first; else `work_key` → candidate editions (context only).
  - **`recurring` / `user_confirmed` + fresh value** → answer locally:
    `resolution_path="knowledge"`, judgment built from the row (stored sources, points,
    value), **no online call**.
  - **`unverified` hit** → `resolution_path="knowledge_assisted"`: run the online judge but
    inject the prior conclusion + its sources as context to *verify or refute* — a narrowed,
    cheaper search that also generates the recurrence signal K-1 needs.
  - **Stale value** (`value_asof` older than `knowledge_value_stale_days`) on an otherwise
    servable row → online for the value question only; keep the identification from the row.
  - `resolution_path` values: `knowledge`, `knowledge_assisted`, `rules`, `online`, `none` —
    additive to the existing contract (today's values still occur).
- **Tests:** recurring hit short-circuits (`run_search` not called, path=`knowledge`);
  unverified hit does not short-circuit and the prompt contains the prior; stale value →
  online; fresh second scan of the same book exercises the K-1 recurrence promotion
  end-to-end.
- **Acceptance criteria:**
  - [ ] Second identification of a *recurring*-known book makes **no online call** (visible
        in `analysis_log`).
  - [ ] Unverified knowledge never answers on its own.
  - [ ] `make eval-offline` ≥ baseline; a live eval run shows the path distribution shifting.
- **Verification:** live smoke — scan the same book three times: online →
  knowledge_assisted (promotes to recurring) → knowledge.

#### PR K-3 — Feedback loop + history UI  *(old PR-5)*

- **Goal / why:** Human confirmation is the only signal that makes the DB ground truth
  rather than a model cache — and corrections are the error-analysis seed the old v7 vision
  wanted (cheaply).
- **Depends on:** K-1 (rows to confirm), K-2 (visible payoff).
- **Files:** modify `web/static/index.html` (✓ Correct / ✗ Wrong / edit control; past-scans
  list), `web/app.py` (`POST /api/feedback`), `store/db.py` (`corrections` table +
  feedback→knowledge write-through); new `tests/test_feedback.py`.
- **Implementation notes:**
  - `POST /api/feedback {submission_id, verdict_correct: bool, corrections: {field: value},
    note}` → confirm sets the matching knowledge row `user_confirmed` (and locks it);
    corrections update the row **and** append to
    `corrections(id, submission_id, field, was, corrected_to, created_at)` — a queryable
    record of *what the system gets wrong*, reviewed at each phase boundary.
  - History: `GET /api/history` already exists; render it.
- **Tests:** confirm flips + locks; corrected fact survives a later low-confidence run;
  corrections rows accumulate; feedback on an unknown submission degrades gracefully.
- **Acceptance criteria:**
  - [ ] One click turns a learned fact into locked ground truth.
  - [ ] Corrections are durably queryable (not just applied).
  - [ ] History visible in the UI.
- **Verification:** live smoke — confirm a verdict, re-identify → `knowledge` path with the
  confirmed fact, unchanged.

---

### Phase 5 — Self-sufficiency

#### PR S-1 — Rules as a resolution step *(gated on measured precision)*

- **Goal / why:** Fill `resolve()` step 2: when the work is known (knowledge hit gives
  publisher/year) and that publisher-era's rules are decisive on the observed signals,
  answer without searching.
- **Depends on:** D-2 (rules live as signals), K-2 (work identification source), M-2 (the
  gate).
- **Implementation notes:** flag-gated `BOOKSCOUT_RULES_RESOLVE` (default off) until a live
  eval shows rules-path precision ≥ the online baseline on covered cases; only then default
  on. `resolution_path="rules"`. Conservative domain: rules answer the *printing* question;
  value still comes from knowledge/online.
- **Acceptance criteria:** flag off → byte-identical behavior; flag on → rules-covered cases
  skip search with eval-proven precision; decision-log entry records the measured numbers.

#### PR S-2 — Image-link junction + corpus export

- **Goal / why:** `images.sha256` is the PK and re-uploads `COALESCE`-overwrite
  `submission_id`/`session_id` (`store/db.py:186–210`) — the same photo used in two
  submissions keeps only the latest link, quietly degrading the dataset the image store
  exists to build. Fix the association model; export the corpus.
- **Files:** `store/db.py` (`image_links(sha256, submission_id, session_id, image_type,
  created_at)` append-only; keep writing the legacy columns during transition), new
  `scripts/export_corpus.py` (`data/exports/corpus.jsonl`: image ↔ extraction ↔ verdict ↔
  feedback), backfill helper from existing rows; extend `tests/test_image_store.py`.
- **Acceptance criteria:** same image in two submissions → two link rows (legacy columns
  untouched semantics); export joins images to fields, verdicts, and corrections — the
  training-data seed, no ML yet.

#### PR S-3 — LocalProvider  *(old PR-6; entry-gated)*

- **Goal / why:** The north-star payoff: resolve most library books with no API key.
- **Depends on:** F-1 (real seam), K-2 (knowledge mass), S-1 (rules resolution), M-2 (gate).
- **Entry criteria (decision point DP-2 — set the numbers from real data, don't guess):**
  trailing knowledge+rules path share and offline verdict accuracy from the live eval reach
  thresholds agreed in the decision log *before* this PR starts. Placeholder shape: "≥ half
  of golden + recent real scans resolve without search; offline accuracy within an agreed
  margin of the online baseline."
- **Implementation notes:** implement the `ModelProvider` Protocol
  (`supports_web_search=False`) — vision via the existing `transformers`/`mlx` backends in
  `vlm_client.py`, judgment via knowledge + rules with online as explicit fallback when a
  key is present. Selectable via `BOOKSCOUT_PROVIDER=local` (F-1's hook) without touching
  `web/app.py`. Embeddings/visual-similarity remain out of scope until after this ships.
- **Acceptance criteria:** local provider selectable by env var alone; with a knowledge hit,
  zero network calls; degraded-but-honest behavior (per §4) when nothing resolves.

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
  if it matters, give it the structured-output treatment in its own PR.
- **SQLite under concurrency.** Fine for single-user local use. If this ever hosts
  multi-user, that's DP-3 territory (auth, rate limiting, WAL/Postgres) — explicitly out of
  scope now.

## 8. Build order & status

| Phase | PR | What | Status |
|-------|----|------|--------|
| — | PR-1 | Evidence gating + `image_type` | ✅ done (`df8ba87`) |
| — | PR-2 | Capability layer + `resolve()` seam | ✅ done |
| — | PR-3a | Content-addressed image store | ✅ done |
| — | PR-3b | Per-image provenance + `analysis_log` | ✅ done (`0bbf51a`) |
| 0 | — | Consolidation & repo hygiene | ✅ done (this change) |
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
K-1 → K-2 → K-3 → S-1/S-2 → S-3. Dependencies are stated per PR; don't start a PR whose
dependencies aren't merged.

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
