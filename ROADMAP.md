# BookScout — Roadmap & Development Guide

> **Single source of truth for where BookScout is going and how to build it.**
> Supersedes `DEVELOPMENT_PLAN.md` (the obsolete CLI/MLX POC plan) and folds in
> `PLAN_LEARNING_AND_LOGGING.md` (whose Phase 1 has shipped). Written for **agent-driven,
> one-PR-at-a-time execution**: every future step below is a discrete PR with files,
> grounded implementation notes, tests, and explicit acceptance criteria.

---

## 1. What BookScout is

A working **web app** for identifying rare book first editions from photos:

```
upload photo(s) → Claude vision reads the page(s) → merge across photos/session →
Claude web-search agent judges edition/printing + value → sourced, confidence-scored
verdict, persisted to SQLite
```

It is **not** the CLI/MLX/Qwen tool the older docs describe — that path
(`pipeline.py`, `matching/`, `rules/`, `verdict/`, `cli.py`) still exists but is **dormant**
and not wired into the web flow. Verified end-to-end on real iPhone (HEIC) photos.

**Two north-star principles drive the roadmap:**

1. **The model call is a swappable blackbox.** Today it's Claude (vision + web search). A
   **formal capability layer** must let a local, search-less model drop in later without
   rewriting the app.
2. **Online search is a means to build the database, not the end state.** The goal is a
   **knowledge DB + rules** that resolves most library books on its own. Online calls are a
   bootstrap data-gathering step and, long-term, a fallback. Every confident online result
   should durably enrich the DB so future identifications need fewer online calls.

Feature richness is preserved throughout: per-photo extraction + merge, sessions (follow-up
photos refine one verdict), deterministic "spotted elements", number-line logic (incl. the
`0`=10 / descending-line handling), evidence gating (a cover identifies the work, not the
edition), value gating by confidence, cited sources, "what to photograph next" guidance, HEIC
support, 429 retries.

---

## 2. North-star architecture (the resolution order)

```mermaid
flowchart LR
  IMG[images] --> EX["EXTRACT (provider: vision)"]
  EX --> MG["MERGE across photos / session"]
  MG --> R1{"1. Knowledge DB hit?"}
  R1 -- yes --> JD["JUDGE -> verdict"]
  R1 -- no --> R2{"2. Rules resolve?"}
  R2 -- yes --> JD
  R2 -- no --> R3["3. ONLINE search (provider.judge)"]
  R3 --> JD
  JD --> CAP["CAPTURE: confident -> write knowledge + store image"]
  CAP -. enriches .-> R1
```

`RESOLVE` runs **cheapest-first**: (1) knowledge DB lookup → (2) deterministic rules →
(3) online search, *only* if 1+2 can't settle it confidently. **Today step 3 does all the
work and steps 1–2 are empty.** The roadmap progressively fills 1–2 from the data step 3
generates, so the system gets cheaper and more self-sufficient over time — and a future local
provider (no web search) leans on 1–2 with online as the fallback.

---

## 3. Current state (shipped)

| Area | Where | Notes |
|------|-------|-------|
| Web app | `src/bookscout/web/app.py`, `web/server.py` (`bookscout-web`) | `POST /api/identify` (multi-photo, sessions), `GET /api/history`, `GET /` upload UI (`web/static/index.html`). |
| Vision | `extraction/extractor.py` → `extract(path)`; `models/vlm_client.py` → `get_vlm_client()` singleton | Backends: `anthropic` (default), `openrouter`, `transformers`; `mlx` raises "not implemented". Downscales to ~1100px to stay under the token rate limit; HEIC via `pillow-heif`. |
| Judge | `search/agent.py` → `run_search(extraction, spotted)` | Single Anthropic Messages call with `tools=[web_search, record_book_judgment]` (auto tool choice + strong instruction to finish via the tool). Single 429 retry via `_anthropic_post`. Providers: `anthropic` (default), `openrouter`. Returns `SearchJudgment`. |
| Merge / signals | `web/spotting.py` | `merge_extractions` (first-non-empty-wins, tracks `image_types_seen`), `spotted_elements`, `is_sufficient`, `has_edition_evidence`, `number_line_signal` (handles `0`=10 / descending lines). |
| Response synthesis | `web/synthesize.py` → `build_response(...)` | Evidence gating, cover confidence cap (`_COVER_CONFIDENCE_CAP = 0.4`), value gating by `settings.value_confidence_threshold`, photo suggestions. |
| Persistence | `store/db.py`, `store/__init__.py` | Plain `sqlite3`, JSON-text columns. Tables: `submissions`, `sessions`. **Images are NOT stored — text only.** `init_db()` idempotent; `save_submission(...)` returns the rowid used as `response["id"]`. |
| Config | `config.py` → `settings` (pydantic-settings) | `BOOKSCOUT_*` prefix; `ANTHROPIC_API_KEY` / `OPENROUTER_API_KEY` aliases. |
| Schemas | `extraction/schemas.py` (`BookExtraction`, `ExtractionResult`), `search/schemas.py` (`SearchJudgment`, `Source`) | `BookExtraction` carries `image_type`, `image_types_seen`, `limitation_statement`, `bce_indicators`. |

**Phase 1 (evidence gating + `image_type`) is done** — commit `df8ba87`. It fixed the
"British first edition from a cover at 65%" bug: photos are classified
(`cover`/`title_page`/`copyright_page`/`limitation_page`/…), only a copyright/limitation page
establishes the edition (`EDITION_EVIDENCE_TYPES`), and `build_response` hard-caps confidence
and voids edition claims when no such page is present. The rationale and diagnosis are
preserved in `PLAN_LEARNING_AND_LOGGING.md`. ~70 tests pass.

---

## 4. Locked decisions

- **Cover-only result:** hedge + hard confidence cap (≤ 0.4), no value, "add the copyright
  page." ✅ shipped (`web/synthesize.py`).
- **Image storage:** ON by default for local use, behind `BOOKSCOUT_STORE_IMAGES` to disable
  (added in PR-3a).
- **Model now:** Anthropic Claude (`ANTHROPIC_API_KEY`) for both vision and web search.
- **Blackbox:** a **formal capability layer** (PR-2), not just documented seams.
- **Knowledge promotion bar:** start conservative — confidence ≥ 0.8 **and** ≥ 2 corroborating
  sources, **or** user-confirmed (PR-4).
- **Conventions (unchanged):** type hints everywhere; Pydantic models for data; Result objects
  over exceptions for expected failures; tests named `test_<what>_<condition>_<expected>`;
  `make format && make lint && make test` green before every PR.

---

## 5. Agent playbook — how to execute a PR in this repo

Every step in §6 is a self-contained PR. For each one:

1. **Branch** off the default branch, e.g. `git checkout -b pr2-capability-layer`.
2. **Build only that PR's scope.** PRs are intentionally small and independently shippable.
   Don't pull later phases forward.
3. **Tests live in `tests/`.** Mirror existing patterns: pure offline tests (no network),
   `monkeypatch` for provider/settings, and thread a `db_path=tmp_path/...` through store
   functions for isolated SQLite (see `tests/test_store.py`, `tests/test_search_agent.py`).
4. **DB changes stay backward-compatible:** additive only. New tables via
   `CREATE TABLE IF NOT EXISTS` in `init_db()`; new columns guarded (try `ALTER TABLE … ADD
   COLUMN`, ignore "duplicate column"). Never break existing rows.
5. **Reuse, don't fork.** Delegate to the existing `extract()`, `run_search()`,
   `get_vlm_client()`, `merge_extractions()`, `build_response()` rather than reimplementing.
6. **Run the gate:** `make format && make lint && make test` (ruff line-length 100; see
   `pyproject.toml`). Add a live smoke when the PR touches the request path.
7. **Update §7's status table** in this file as part of the PR.
8. **Definition of done:** acceptance criteria checked, tests green, response contract
   unchanged unless the PR explicitly says so, ROADMAP status updated.

**Run the app locally:** `ANTHROPIC_API_KEY=sk-ant-… bookscout-web` → open
`http://127.0.0.1:8000`. (`bookscout-web` is `web.server:run`; it calls `init_db()` then
launches uvicorn.)

---

## 6. The PR-by-PR plan

> Template for each PR — keep all fields.
> **Goal / why · Depends on · Files · Implementation notes · Tests · Acceptance criteria ·
> Verification.**

### PR-2 — Model capability layer + `resolve()` seam  *(Phase 2)*

- **Goal / why:** Introduce the blackbox seam. It's structural and cheap, every later phase
  is written behind it, and it creates the explicit hook where local DB/rules resolution will
  plug in *ahead of* online search. Ships behavior-identical to today.
- **Depends on:** none.
- **Files:**
  - **New** `src/bookscout/models/provider.py`.
  - **New** `src/bookscout/web/resolve.py`.
  - **Modify** `src/bookscout/web/app.py` (call `resolve(...)`).
  - **New** `tests/test_provider.py`.
- **Implementation notes:**
  - Define a `ModelProvider` Protocol (use `typing.Protocol`):
    - `extract(self, image_path: Path) -> ExtractionResult`
    - `judge(self, extraction: BookExtraction, spotted: list[dict]) -> SearchJudgment`
    - `capabilities -> ProviderCapabilities` (a small Pydantic/`dataclass` with
      `supports_vision: bool`, `supports_web_search: bool`).
  - `AnthropicProvider` delegates: `extract` → `bookscout.extraction.extract`; `judge` →
    `bookscout.search.run_search`. **No behavior change** — it's a thin wrapper.
    `supports_web_search = settings.search_provider in {"anthropic", "openrouter"}`,
    `supports_vision = True`. Add a `get_provider()` selector (defaults to `AnthropicProvider`),
    mirroring `get_vlm_client()`'s singleton style.
  - `resolve(merged, spotted, provider=None) -> tuple[SearchJudgment | None, str]` in
    `web/resolve.py` runs cheapest-first:
    1. `_knowledge_lookup(merged)` — **stub returning `None`** (filled in PR-4).
    2. `_rules_resolve(merged, spotted)` — **stub returning `None`** (future; reuse candidate
       below).
    3. fall through to `provider.judge(merged, spotted)`.
    Return `(judgment, resolution_path)` where `resolution_path ∈ {"knowledge","rules","online"}`;
    today it is always `"online"`, so output is byte-identical.
  - In `web/app.py:_identify`, replace the direct `judgment = run_search(merged, spotted) if
    sufficient else None` (~line 132) with `judgment, _path = resolve(merged, spotted) if
    sufficient else (None, "none")`. Keep the `sufficient` gate. Stash `_path` for PR-3b's
    `analysis_log`.
  - **Reuse candidate (note in code, don't build):** the dormant `rules/engine.py` +
    `data/publishers.json` are the natural home for step 2's deterministic rules.
- **Tests to add:**
  - `test_capabilities_reflect_search_provider` — anthropic/openrouter → `supports_web_search`
    True; an unknown provider → False.
  - `test_resolve_falls_through_to_online_when_stubs_empty` — stubs return None →
    `provider.judge` called, path == `"online"`.
  - `test_anthropic_provider_judge_delegates_to_run_search` — monkeypatch `run_search`, assert
    it's called with the same args.
- **Acceptance criteria:**
  - [ ] All existing tests still pass; no change to the `/api/identify` JSON contract.
  - [ ] `resolve()` exists and returns a `resolution_path`, defaulting to `"online"`.
  - [ ] `app.py` routes through `resolve()`, not `run_search()` directly.
  - [ ] A `LocalProvider` could be added later by implementing the Protocol — documented in a
        module docstring.
- **Verification:** `make test`; live smoke — upload the real HEIC copyright page → identical
  full verdict to before.

### PR-3a — Content-addressed image store + `images` table  *(Phase 3, part 1)*

- **Goal / why:** "Database-building first." Durably keep the actual photos (not just text) —
  the raw material for the knowledge DB and any future local visual model.
- **Depends on:** PR-2 (uses the same request path; not strictly required but ordered after).
- **Files:**
  - **New** `src/bookscout/store/images.py`.
  - **Modify** `src/bookscout/store/db.py` (`images` table + `save_image()`),
    `store/__init__.py` (export).
  - **Modify** `src/bookscout/config.py` (`BOOKSCOUT_STORE_IMAGES`, `BOOKSCOUT_IMAGE_DIR`).
  - **Modify** `src/bookscout/web/app.py` (store bytes during the existing loop).
  - **Modify** `.gitignore` (`data/images/`).
  - **New** `tests/test_image_store.py`.
- **Implementation notes:**
  - `store_image(data: bytes, suffix: str, image_type: str | None) -> ImageRecord` (Pydantic):
    compute `sha256`, write to `<BOOKSCOUT_IMAGE_DIR>/<sha256><suffix>` (default
    `data/images/`); if the file already exists, **dedupe** (don't rewrite). Read width/height
    via PIL (already a dep; see `_image_to_jpeg_base64` in `models/vlm_client.py`). Record
    `mime`, `bytes` length. Gated by `settings.store_images` — when off, do nothing and return
    `None`.
  - `images` table: `sha256 TEXT PRIMARY KEY, stored_path, mime, width, height, bytes,
    submission_id, session_id, image_type, created_at`. Add `save_image(record, submission_id,
    session_id, db_path=None)`; create the table in `init_db()`.
  - `web/app.py` already holds the raw bytes in `data` (the `await f.read()` at ~line 82) before
    deleting the tempfile — call `store_image` there, collect records, and link them to the
    submission after `save_submission` returns the id (and to `session_id`).
  - Add a small orphan-GC helper (function is fine; a CLI wrapper is optional) and note it.
- **Tests to add:**
  - `test_store_image_roundtrip_writes_file_and_row`.
  - `test_store_image_identical_bytes_dedupe_single_file`.
  - `test_store_image_disabled_writes_nothing` (`monkeypatch` `settings.store_images = False`).
- **Acceptance criteria:**
  - [ ] Uploaded images persist under `BOOKSCOUT_IMAGE_DIR`, deduped by sha256.
  - [ ] `images` rows link to submission + session + `image_type`.
  - [ ] `BOOKSCOUT_STORE_IMAGES=0` fully disables storage; no file/row written.
  - [ ] `data/images/` is gitignored.
- **Verification:** `make test`; live smoke — upload, confirm a file appears under
  `data/images/` and a row in `images`; re-upload the same file → no duplicate.

### PR-3b — Per-image provenance + `analysis_log`  *(Phase 3, part 2)*

- **Goal / why:** Make every run fully auditable — "show me everything it analyzed and used."
- **Depends on:** PR-2 (`resolution_path`), PR-3a (`images`).
- **Files:**
  - **Modify** `src/bookscout/web/spotting.py` (provenance), `web/synthesize.py` or
    `web/app.py` (assemble `analysis_log`), `store/db.py` (`analysis_json` column),
    `web/static/index.html` (details panel).
  - **New** `tests/test_analysis_log.py`; extend `tests/test_spotting.py`.
- **Implementation notes:**
  - `web/app.py` currently discards the per-image `extractions` list after merging — **retain
    it**. Add `merge_with_provenance(extractions) -> tuple[BookExtraction, dict[str, int]]`
    returning, per merged scalar field, the index of the image that supplied it. Keep
    `merge_extractions` working (have it call the new function and drop the map, or keep it as
    the back-compat wrapper).
  - Assemble an `analysis_log` block on the response (additive — does not change existing keys):
    images seen (`index`, `image_type`, `fields_found`), `field_provenance`, signals observed
    vs used, agent prompt size + `n_sources`, per-stage `timing_ms` (extract/merge/resolve),
    `model_id` + `capabilities`, and `resolution_path` from PR-2.
  - Add `analysis_json` column to `submissions` (guarded `ALTER TABLE`); persist alongside the
    existing JSON columns in `save_submission`.
  - UI: a collapsible `<details>` "Analysis details" under the verdict in `index.html`, mirroring
    the existing Sources dropdown. Add an `images.jsonl` manifest export util (image ↔ fields ↔
    verdict) as the dataset seed.
- **Tests to add:**
  - `test_merge_with_provenance_tracks_source_image`.
  - `test_analysis_log_has_expected_shape` (keys present; `resolution_path` recorded).
- **Acceptance criteria:**
  - [ ] Response carries an `analysis_log` block; existing keys unchanged.
  - [ ] Provenance maps each merged field to the contributing image index.
  - [ ] `submissions.analysis_json` is populated; UI panel renders without breaking the
        headline.
- **Verification:** `make test`; live smoke — multi-photo upload → expand "Analysis details",
  confirm per-image fields, provenance, timing, and `resolution_path`.

### PR-4 — Knowledge DB: capture + resolve-before-search  *(Phase 4)*

- **Goal / why:** The core of "build the database." Turn confident online results into reusable
  facts and consult them *before* paying for an online call.
- **Depends on:** PR-2 (`resolve()` step 1 hook), PR-3b (`analysis_log` shows the path).
- **Files:**
  - **Modify** `src/bookscout/store/db.py` (`knowledge` table + read/write helpers).
  - **New** `src/bookscout/knowledge/__init__.py`, `knowledge/store.py` (or `promote.py` +
    `lookup.py`).
  - **Modify** `src/bookscout/web/resolve.py` (fill step 1 + call `promote` after a judgment),
    `config.py` (thresholds).
  - **New** `tests/test_knowledge.py`.
- **Implementation notes:**
  - `knowledge` table: `work_key TEXT, title, author, publisher, year, country,
    first_edition_points TEXT, value_low, value_high, value_asof, confidence, evidence_count,
    source_urls TEXT, confirmed_by_user INTEGER DEFAULT 0, created_at, updated_at`. `work_key`
    = normalized `title|author` (lowercased, punctuation/whitespace collapsed).
  - `promote(judgment, merged, ...)`: write/merge a row **only** when
    `confidence >= settings.knowledge_promote_confidence` (0.8) **and**
    `len(sources) >= settings.knowledge_min_sources` (2), **or** `confirmed_by_user`. Auto-
    captured rows get `confirmed_by_user=0` ("learned, unverified"). Increment `evidence_count`
    on corroboration. **Never** overwrite a `confirmed_by_user=1` row with a model guess.
  - `lookup(merged) -> KnowledgeHit | None`: match on `work_key` (+ edition signals when
    present). Treat a value as stale if `value_asof` older than the configured window → mark for
    re-verify rather than trust blindly.
  - Wire `resolve()` step 1: on a confident, fresh hit, **use it and skip or narrow** the online
    call, setting `resolution_path="knowledge"`. Call `promote()` after each online judgment.
  - New settings: `knowledge_promote_confidence=0.8`, `knowledge_min_sources=2`,
    `knowledge_value_stale_days` (e.g. 180).
  - **Reuse candidate (flag, don't build here):** `rules/engine.py` + `data/publishers.json`
    for `resolve()` step 2.
- **Tests to add:**
  - `test_promote_below_bar_not_written` / `test_promote_at_bar_written_unverified`.
  - `test_lookup_hit_short_circuits_online` (`resolution_path == "knowledge"`, `run_search`
    not called).
  - `test_user_confirmed_fact_not_overwritten_by_guess`.
- **Acceptance criteria:**
  - [ ] Confident judgments (≥ 0.8, ≥ 2 sources) land in `knowledge`, flagged unverified.
  - [ ] A second identification of a known book hits the **knowledge path** (visible in
        `analysis_log`) and skips/narrows the online call.
  - [ ] User-confirmed facts are never clobbered by a later model guess.
- **Verification:** `make test`; live smoke — identify a book once (online), then again →
  second run shows `resolution_path: "knowledge"` and makes no/narrowed web-search call.

### PR-5 — Feedback loop + history UI  *(Phase 5)*

- **Goal / why:** The actual "learning." User confirmation is the strongest signal; it elevates
  the DB from "model cache" to ground truth.
- **Depends on:** PR-4.
- **Files:** **Modify** `web/static/index.html` (✓ Correct / ✗ Wrong / edit control; surface
  history), `web/app.py` (`POST /api/feedback`; the `GET /api/history` endpoint already
  exists), `store/db.py` (feedback write → `knowledge.confirmed_by_user`). **New**
  `tests/test_feedback.py`.
- **Implementation notes:** a confirmation sets `confirmed_by_user=1` and locks the matching
  `knowledge` row; a correction edits it. Surface saved history (data already in `submissions`
  via `list_submissions`).
- **Tests to add:** `test_feedback_confirm_sets_confirmed_flag`;
  `test_confirmed_fact_survives_later_low_confidence_run`.
- **Acceptance criteria:**
  - [ ] `POST /api/feedback` flips `confirmed_by_user` and locks the fact.
  - [ ] History is visible in the UI.
- **Verification:** `make test`; live smoke — confirm a verdict, re-identify → the confirmed
  fact is used and unchanged.

### PR-6 — Local-first provider  *(Phase 6, future)*

- **Goal / why:** The north-star payoff. Once the DB has mass, resolve most library books
  locally.
- **Depends on:** PR-4 (knowledge), the eventual step-2 rules.
- **Files:** **New** `LocalProvider` in `models/provider.py` (or a sibling module).
- **Implementation notes:** `supports_web_search=False`; slots behind PR-2's interface. The
  `resolve()` orchestrator simply won't call online search and leans on knowledge + rules +
  cheap visual matching, with online as the explicit fallback for the unresolved tail. **ML /
  embeddings / similarity search are out of scope until this PR.**
- **Acceptance criteria:**
  - [ ] A local provider can be selected without touching `web/app.py`.
  - [ ] With it active and a knowledge hit, no online call is made.

---

## 7. Build order & status

| PR | What | Status |
|----|------|--------|
| 1 | Evidence gating + `image_type` | ✅ done (`df8ba87`) |
| 2 | Model capability layer + `resolve()` seam | ✅ done |
| 3a | Content-addressed image store + `images` table | ✅ done |
| 3b | Per-image provenance + `analysis_log` | ✅ done |
| 4 | Knowledge DB: capture + resolve-before-search | next |
| 5 | Feedback loop + history UI | then |
| 6 | Local-first provider | future |

```
PR-2 (capability layer + resolve seam)
   ├─ PR-3a (image store) ──> PR-3b (provenance + analysis_log)
   └─ PR-4 (knowledge: capture + resolve-before-search)
              └─ PR-5 (feedback + history UI)
                         └─ PR-6 (local provider — future)
```

Recommended: **PR-2 → review → PR-3a → PR-3b → PR-4 → PR-5**; PR-6 later.

---

## 8. Cross-cutting risks

- **Anthropic 30k input-tokens/minute rate limit.** Already mitigated by image downscaling
  (`models/vlm_client.py`) and single-call search with 429 retry. The real long-term mitigation
  is the **knowledge lookup (PR-4)** — fewer online calls.
- **Promotion-bar tuning (PR-4).** Too loose pollutes the DB, too strict starves it. Start at
  0.8 + 2 sources and adjust against real user confirmations.
- **Image-store disk growth (PR-3a).** `BOOKSCOUT_STORE_IMAGES` off-switch + orphan GC; an
  optional total-size cap is TBD.

---

## 9. Doc housekeeping / known drift

- `DEVELOPMENT_PLAN.md` is the obsolete CLI/MLX phase plan — now a pointer to this file.
- `PLAN_LEARNING_AND_LOGGING.md` is retained for the Phase 1 rationale (shipped) and the cover
  bug diagnosis.
- `ARCHITECTURE.md` / `pyproject.toml` description still carry CLI/MLX-era language (e.g.
  `typer`, `thefuzz`, the `mlx` extra) tied to the **dormant** CLI path; leave as-is until that
  path is formally removed or revived.
