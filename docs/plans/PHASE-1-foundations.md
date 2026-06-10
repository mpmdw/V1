# Phase 1 — Foundations: make the seams honest

> Plan of record: [`../../ROADMAP.md`](../../ROADMAP.md) (status: §8 · invariants: §4).
> Execution protocol: [`README.md`](README.md). PRs in order: **F-1 → F-2 → F-3 → F-4**.

## Mission

Fix the four structural dishonesties everything later builds on, while changing **zero
observable behavior** (other than latency improving and new additive response fields):

1. The "swappable provider" seam exists but the live path bypasses it for vision (F-1).
2. The async handler blocks the event loop with synchronous network calls and sleeps (F-2).
3. Failures are invisible to anything programmatic, and nothing records what a scan costs (F-3).
4. Identical photos re-pay the vision call despite a content-addressed store (F-4).

Cheap now, expensive later: Phase 4's knowledge work and Phase 5's LocalProvider sit
directly on these seams.

## Entry criteria (verify before starting)

```bash
git checkout main && git pull --ff-only 2>/dev/null; git log --oneline -1   # at/after 29253d2
PATH="$PWD/.venv/bin:$PATH" make test                                       # 87 passed
touch README.md                                                             # access check
```

## Assumptions & plan risks (reflect on these as you work)

- **A1:** `AnthropicProvider` is a faithful wrapper — `extract()`/`run_search()` have no
  call sites that would bypass a provider swap besides `web/app.py`. *Falsify by:* grepping
  for `from bookscout.extraction import extract` / `run_search` outside tests. If more call
  sites exist, F-1's scope grows — record it.
- **A2:** `anyio` is importable from the app env (ships with Starlette). *Falsify by:*
  `.venv/bin/python -c "import anyio"`. If missing, F-2 needs a dependency decision.
- **A3:** Parallel extraction at concurrency 2 stays under the 30k tokens/min limit for
  typical 2–4 photo sessions. *Falsify by:* watching for 429s during F-2's live smoke. If it
  trips, default to 1 and note it for M-2's cost baseline.
- **A4:** Anthropic/OpenRouter responses expose a `usage` block on both the vision and
  search paths. *Falsify early in F-3* by inspecting one real response of each kind.

---

## PR F-1 — Route extraction through the provider; real provider selection

- **Goal / why:** `web/app.py:97` calls `extract(tmp_path)` directly, so
  `ModelProvider.extract` (`models/provider.py:53`) is dead code on the live path — a future
  `LocalProvider` would swap the judge but not vision. Wire the seam; add the selection
  hook. Behavior-identical.
- **Depends on:** none.
- **Scope boundaries:** no async changes (that's F-2); no new providers; no capability
  redesign — `AnthropicProvider.capabilities` keeps reading `settings.search_provider`
  (`provider.py:69-76`), because that *is* its config.
- **Files:** modify `src/bookscout/web/app.py`, `src/bookscout/models/provider.py`,
  `src/bookscout/config.py`; extend `tests/test_provider.py`; **update**
  `tests/test_session_http.py` (see step 3).

### Work breakdown

1. `config.py`: add `provider: str = "anthropic"` (env `BOOKSCOUT_PROVIDER`) near the
   backend settings.
   **CP1:** `BOOKSCOUT_PROVIDER=x .venv/bin/python -c "from bookscout.config import Settings; print(Settings().provider)"` → `x`.
2. `provider.py`: `get_provider()` selects on `settings.provider`; unknown value raises
   `ValueError` with the valid options listed. Keep the singleton (`provider.py:86-94`) but
   key the cache so tests can monkeypatch settings and reset (simplest: check
   `settings.provider` inside and store per-name, or expose a `_reset_provider()` test
   helper mirroring how `get_vlm_client()` is handled in tests).
   **CP2:** new unit tests pass: `test_get_provider_unknown_name_raises`,
   `test_get_provider_default_is_anthropic`.
3. `web/app.py`: replace the direct call at `app.py:97` with
   `get_provider().extract(Path(tmp_path))`; delete the `from bookscout.extraction import
   extract` import (line 15). Keep the `BookExtraction` schema import.
   **Existing-test migration (load-bearing):** `tests/test_session_http.py:50` patches
   `appmod.extract` — that symbol disappears. Repoint the fake at the provider seam (e.g.
   monkeypatch `provider_mod._extract`, mirroring how line 55 already patches
   `provider_mod._run_search`, or inject a fake provider via a patched `get_provider`).
   **CP3:** `grep -n "extract(" src/bookscout/web/app.py` shows only the provider call;
   `grep -rn "from bookscout.extraction import extract\|from bookscout.search import" src/bookscout/web/` → empty.
4. Full gate.
   **CP4:** `make format && make lint && make test` green (87+ tests).

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test
BOOKSCOUT_PROVIDER=bogus .venv/bin/python -c "from bookscout.models.provider import get_provider; get_provider()"  # expect ValueError naming valid options
# Live smoke (needs ANTHROPIC_API_KEY): bookscout-web → upload one copyright page
#   → verdict identical in shape and substance to a pre-change run.
```

### Acceptance criteria

- [ ] Live request path reaches vision **and** judge only through `ModelProvider`.
- [ ] `BOOKSCOUT_PROVIDER` selects the provider; unknown → clear startup error; default unchanged.
- [ ] `/api/identify` response unchanged for identical inputs (compare a recorded response).
- [ ] No request-path imports of `extraction.extract`/`search.run_search` remain in `web/`.

### Reflection (PR-specific, beyond R1–R5)

- Did grep find any other direct model-call sites (A1)? List them in the worklog even if
  out of scope.
- Is the singleton reset story clean enough for F-2's concurrency tests to reuse?

**Abort if:** making `test_session_http.py` pass requires changing response content (that
signals the wrapper isn't behavior-identical — investigate before proceeding).

---

## PR F-2 — Stop blocking the event loop; parallelize per-image extraction

- **Goal / why:** `_identify` is `async def` but does sync blocking I/O: serial per-image
  vision calls (`web/app.py:89–111`) and the judge call (`web/app.py:153`) whose 429 retry
  sleeps up to 20s on the loop (`search/agent.py:246–267`). One scan freezes the whole
  server; N photos cost N×latency.
- **Depends on:** F-1 (one choke point: the provider).
- **Scope boundaries:** no streaming/SSE, no job queue, no retry redesign (the `time.sleep`
  becomes harmless in a worker thread). Don't parallelize the judge (single call).
- **Files:** modify `src/bookscout/web/app.py`, `src/bookscout/config.py`
  (`extract_concurrency: int = 2`); new `tests/test_app_concurrency.py`.

### Work breakdown

1. Config: add `extract_concurrency` (env `BOOKSCOUT_EXTRACT_CONCURRENCY`, default 2 —
   deliberate, see A3).
   **CP1:** settings test passes.
2. Restructure the upload loop (`app.py:89–111`): read all bytes + write all tempfiles
   first (sequential, cheap), then run extractions concurrently —
   `anyio.to_thread.run_sync` per image under a `CapacityLimiter(settings.extract_concurrency)`,
   collecting into a **pre-sized list by index** (order is load-bearing: `field_provenance`
   indices, `image_types_seen` order, and the session seed at index 0 in `app.py:139` all
   assume upload order). Per-image failures keep today's semantics: failure string into
   `errors`, no exception escapes one image's task. Unlink all tempfiles in one `finally`.
   **CP2:** `test_extractions_run_concurrently_order_preserved` — fake provider `extract`
   sleeping 0.2s ×3 → wall < 0.5s, provenance indices match upload order.
3. Wrap the judge: `judgment, path = await anyio.to_thread.run_sync(lambda: resolve(merged, spotted))`
   (keep the `sufficient` gate as is, `app.py:153`).
   **CP3:** `test_history_responds_while_identify_inflight` — fake judge sleeping 0.5s; a
   concurrent `GET /api/history` (second thread against `TestClient`) returns in < 0.3s.
   If this proves flaky in CI, downgrade to asserting the handler awaits a thread (patch
   `anyio.to_thread.run_sync` and assert it was used for extract+judge) and note the
   substitution in the worklog.
4. Sweep for any remaining sync I/O on the loop in the identify path (`save_session`,
   `save_submission`, `store_image` are SQLite/file ops — measure: they're local and fast;
   wrap them too only if trivial, otherwise note as accepted residual in the worklog).
   **CP4:** full gate green.

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test
# Live smoke: 3-photo upload — wall time ≈ slowest photo + judge, not the sum;
# /api/history in a second tab responds instantly during the scan; watch logs for 429s (A3).
```

### Acceptance criteria

- [ ] No synchronous network call or sleep executes on the event loop in the identify path.
- [ ] Multi-photo extraction wall time ≈ slowest single photo (test-proven).
- [ ] Provenance / `image_types_seen` / session behavior identical for identical inputs.
- [ ] Concurrency bounded by `BOOKSCOUT_EXTRACT_CONCURRENCY`.

### Reflection (PR-specific)

- Did the live smoke show 429 pressure at concurrency 2 (A3)? Record observed latency
  before/after for the worklog — M-2 will want the numbers.
- Are the SQLite writes (step 4) worth moving off-loop, or measurably negligible?

**Abort if:** order preservation can't be guaranteed under the chosen concurrency primitive
— ordering correctness beats parallelism; ship the judge-wrap alone and respec.

---

## PR F-3 — Honest errors + token-usage capture

- **Goal / why:** (1) Every failure returns HTTP 200 with prose caveats — invisible to
  programmatic clients; `init_db()` failure at import is silently swallowed
  (`web/app.py:35–38`). (2) The north star is "cheaper over time" but nothing records what
  a scan costs; API responses carry `usage`.
- **Depends on:** F-1/F-2 ordering only (rebase-level, no hard dependency).
- **Scope boundaries:** HTTP status codes do NOT change (degrade-to-200 is a §4 invariant);
  no dollar math in the app (tokens only — rates belong in eval scripts); no retry changes.
- **Files:** modify `extraction/schemas.py` + `search/schemas.py` (additive
  `usage: dict[str, int] | None = None`), `models/vlm_client.py` + `search/agent.py` (lift
  `usage` from responses), `web/synthesize.py` (totals into `analysis_log.agent.usage`),
  `web/app.py` (`ok` + `error_kind`, additive; `logging.warning` on init failure); extend
  `tests/test_analysis_log.py`, `tests/test_session_http.py`.

### Work breakdown

1. **Verify A4 first:** inspect one real vision response and one search response (or their
   shapes in existing fixtures) for the `usage` block; note field names per backend
   (`transformers` backend → `None`).
   **CP1:** worklog note with the exact observed shapes.
2. Schemas: additive `usage` on `ExtractionResult` and `SearchJudgment`. Capture in
   `vlm_client.py` (anthropic + openrouter branches) and `agent.py` (`_run_anthropic`
   around the `body` parse; `_run_openrouter` from `resp.json()["usage"]`).
   **CP2:** unit tests with fake responses see usage propagate.
3. `synthesize.build_analysis_log`: sum per-image extraction usage + judge usage into
   `agent.usage = {vision_input_tokens, vision_output_tokens, search_input_tokens,
   search_output_tokens}` (zeros/None-safe).
   **CP3:** `test_analysis_log_includes_usage_totals` passes; totals persist via the
   existing `analysis_json` column (no schema change).
4. Response honesty: top-level `ok: bool` + `error_kind: str | None` with
   `error_kind ∈ {extraction_failed, search_unavailable, rate_limited, server_error}`.
   Mapping: all-images-unreadable → `extraction_failed`; `judgment.error` containing the
   rate-limit message (`agent.py:304-307`) → `rate_limited`; other `judgment.error` →
   `search_unavailable`; the last-resort handler (`app.py:59-71`) → `server_error`;
   insufficient-evidence is a **valid result** → `ok: true, error_kind: null`.
   `init_db` except branch gains `logging.getLogger(__name__).warning(...)`.
   **CP4:** degraded-path tests assert the right `error_kind`; happy path `ok=true`.
5. Full gate.

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test
# Live smoke: one scan → analysis_log.agent.usage has nonzero vision+search tokens;
# then unset ANTHROPIC_API_KEY, restart, scan → ok:false, error_kind:"search_unavailable",
# response still renders in the UI.
```

### Acceptance criteria

- [ ] Every scan records per-stage token usage in `analysis_log` (and the DB).
- [ ] `ok`/`error_kind` distinguish the four failure kinds; insufficient evidence is not an error.
- [ ] Contract additive — every pre-existing key untouched; UI unaffected.
- [ ] `init_db` failure is logged, not silent.

### Reflection (PR-specific)

- What does one typical scan cost in tokens (vision vs search split)? Put the number in the
  worklog — it seeds M-2's cost baseline and validates the F-4/K-2 savings story.

**Abort if:** `usage` isn't available on some path (A4 false) — capture what exists, record
the gap, don't fake numbers.

---

## PR F-4 — Extraction cache (content-addressed, like the image store)

- **Goal / why:** the image store already sha256s every upload, but re-uploading the same
  photo re-pays the vision call. A `(sha256, model_id, prompt_version) → extraction` cache
  is nearly free, cuts the common re-scan cost, and eases the rate limit.
- **Depends on:** F-1 (single extract choke point); F-3 (usage makes the savings visible).
- **Scope boundaries:** cache **extractions only** — never judgments (those go through the
  knowledge DB in Phase 4 with trust semantics, not a blind cache). No eviction policy yet
  (rows are tiny text; revisit if it ever matters).
- **Files:** modify `src/bookscout/store/db.py` (table + `get_cached_extraction` /
  `save_cached_extraction`), `src/bookscout/extraction/prompts.py` (`PROMPT_VERSION = 1`),
  `src/bookscout/web/app.py` (hash → lookup → extract-on-miss → save; `cache_hit` per image
  in `analysis_log.images[]`), `config.py` (`extraction_cache: bool = True`); new
  `tests/test_extraction_cache.py`.

### Work breakdown

1. DB: `extraction_cache(sha256 TEXT, model_id TEXT, prompt_version INTEGER,
   extraction_json TEXT, created_at TEXT, PRIMARY KEY (sha256, model_id, prompt_version))`
   in `init_db()` (additive, `CREATE TABLE IF NOT EXISTS`); read/write helpers threading
   `db_path` like the rest of `store/db.py`.
   **CP1:** store round-trip test passes against `tmp_path` DB.
2. `prompts.py`: add `PROMPT_VERSION = 1` with a comment: *bump on any change to the
   extraction prompt or schema-relevant behavior*.
   **CP2:** lint passes; constant imported where the cache key is built.
3. `web/app.py`: compute `sha256(data)` in the upload loop (independent of
   `store_images` — the cache is text); on hit, deserialize
   `BookExtraction.model_validate_json` and **skip** the provider call; on miss, extract
   then `save_cached_extraction` only when `result.success`. Mark each
   `analysis_log.images[]` entry with `cache_hit: bool`. Interacts with F-2: the lookup
   happens inside each image's task, before the limiter-guarded provider call.
   **CP3:** `test_second_identical_upload_skips_extract_call` (provider fake counts calls:
   first run 1, second run 0, responses equivalent; second run's image entry has
   `cache_hit: true`).
4. Settings switch + invalidation tests.
   **CP4:** `test_cache_disabled_extracts_every_time`,
   `test_prompt_version_bump_misses_cache`, `test_failed_extraction_not_cached` pass; full
   gate green.

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test
# Live smoke: upload the same photo twice — second run returns near-instantly with
# cache_hit:true and (per F-3) zero vision tokens; BOOKSCOUT_EXTRACTION_CACHE=0 restores
# the old behavior.
```

### Acceptance criteria

- [ ] Identical re-upload performs zero vision calls (test-proven; token-visible via F-3).
- [ ] Cache keys on (sha256, model_id, prompt_version); failures never cached.
- [ ] `BOOKSCOUT_EXTRACTION_CACHE=0` restores today's behavior exactly.
- [ ] Sessions/provenance/image-store behavior unchanged.

### Reflection (PR-specific)

- Does a cached extraction make any response field *stale-looking* (e.g. timing_ms shape)?
  Confirm `analysis_log` stays truthful about what actually ran.

**Abort if:** wiring the cache cleanly requires reordering F-2's concurrency structure —
respec rather than tangle the two.

---

## Phase exit review (run after F-4 merges)

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test
git log --oneline main | head -8     # F-1..F-4 merged
```

- [ ] All four PRs merged; gate green on `main`; ROADMAP §8 rows updated.
- [ ] §4 invariants spot-checked: one full live scan compared against a pre-Phase-1
      recording — identical except additive keys (`ok`, `error_kind`, `usage`, `cache_hit`)
      and faster wall time.
- [ ] Numbers recorded in the worklog: multi-photo latency before/after (F-2), tokens per
      typical scan (F-3), cache-hit latency (F-4).
- **Reflect on the plan:** re-read Phase 2's entry criteria and assumptions. Did Phase 1
  learn anything that changes M-1/M-2 (e.g. real token costs alter the live-eval budget;
  429 pressure alters concurrency advice)? Edit `PHASE-2-measurement.md` accordingly **now**
  and note the edits in its worklog preamble.
- [ ] FEATURES.md: move the four rows from Planned to Shipped.

## Worklog

> Append entries here per the template in [`README.md`](README.md). Newest last.
