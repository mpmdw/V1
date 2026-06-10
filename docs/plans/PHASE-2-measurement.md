# Phase 2 — Measurement: the missing keel

> Plan of record: [`../../ROADMAP.md`](../../ROADMAP.md) (status: §8 · invariants: §4).
> Execution protocol: [`README.md`](README.md). PRs in order: **M-1 → M-2 → M-3**.
> May interleave with Phase 1 (M-1 has no Phase-1 dependencies; M-2 wants F-3's usage data).

## Mission

Give the project ground truth and a number. The POC had a falsifiable target (>80% on
labeled images); the web pivot dropped it — since then the only validation is one anecdote,
and every gate in the system (cover cap 0.4, value threshold 0.5, the planned 0.8 promotion
bar) consumes **model-self-reported confidence that has never been checked against
reality**. This phase builds the golden set, the eval harness (offline replay + live), a
committed baseline, and calibrated thresholds. **This phase gates Phase 4** (locked
decision: measurement before learning).

## Entry criteria

```bash
git checkout main && PATH="$PWD/.venv/bin:$PATH" make test    # green
ls data/images/ | head -3                                     # stored photos exist (PR-3a) — M-1 seeds from these
# For M-2's --live baseline: ANTHROPIC_API_KEY set; F-3 merged (token capture) strongly preferred.
```

## Assumptions & plan risks

- **A1:** The user's shelf + prior scans can yield ≥ 20 labelable cases meeting the
  composition floor. *Falsify by:* counting candidates in `submissions`/`data/images/`. If
  short, the user photographs more books — **the agent cannot create golden cases alone**
  (see M-1 CP3); plan a user session.
- **A2:** Recorded extraction/judgment JSONs replayed through the deterministic layers
  (merge → spotting → synthesize) reproduce responses byte-stably (no wall-clock or RNG in
  that path). *Falsify by:* replaying one case twice and diffing. `timing_ms` will differ —
  exclude volatile keys from comparison and list them explicitly in the harness.
- **A3:** ~20 live cases ≈ affordable (rough order: 20 × (1–3 vision + 1 search) calls).
  F-3's worklog token numbers refine this before the first `--live` run.
- **A4:** Market values drift; the golden set treats value as directional only — accuracy
  metrics never score value ranges as pass/fail.

---

## PR M-1 — Golden set: labeled ground truth for the live path

- **Goal / why:** every later phase (publisher rules, knowledge, local provider) needs a
  fixed set of labeled cases to be judged against. Without it, "did D-1 help?" is vibes.
- **Depends on:** none (PR-3a's stored images help seeding).
- **Scope boundaries:** no eval logic (that's M-2); no threshold changes (M-3); golden
  **images** stay out of git (personal photos) — the **manifest** and schema are tracked.
- **Files:** new `data/golden/manifest.json`, `data/golden/images/` (gitignored); new
  `src/bookscout/evalsets.py` (schema + loader); new `scripts/promote_to_golden.py`;
  modify `.gitignore`; new `tests/test_evalsets.py`.

### Work breakdown

1. `evalsets.py`: Pydantic case schema —
   `GoldenCase{id, images: [GoldenImage{path, expected_image_type}], expected:
   {title, author, publisher, year, is_first_edition: bool|None, first_printing: bool|None},
   evidence_class: Literal["cover_only","copyright_present"], truth_source: str,
   value_hint: str|None, notes: str|None}` + `load_golden(manifest_path) -> list[GoldenCase]`
   that validates and resolves image paths (missing file = validation error). Manifest
   header documents "how to add a case" in one paragraph.
   **CP1:** `tests/test_evalsets.py` green: round-trip, malformed-case rejection,
   missing-image rejection.
2. `scripts/promote_to_golden.py`: given a submission id (or `--latest N`), copy its stored
   images from `data/images/` into `data/golden/images/<case-id>/` and emit a case skeleton
   into the manifest with `expected` pre-filled from the submission's extraction and
   `truth_source: "UNVERIFIED — fill in"`. Skeletons are **not** valid golden cases until a
   human verifies labels.
   **CP2:** run against a fixture DB in tests; run once against the real `bookscout.db`
   (read-only effect on it) and eyeball the skeleton.
3. **Seeding — requires the user.** Generate skeletons from real history; then **stop and
   hand the user a labeling task**: verify/correct each `expected`, set `truth_source`
   (owned copy / dealer listing / bibliography URL), and photograph additional books to
   meet the composition floor — ≥ 20 total, of which ≥ 3 `cover_only`, ≥ 2 known later
   printings, ≥ 2 BCE copies, ≥ 1 limitation page.
   **CP3 (user checkpoint):** user confirms labels; `load_golden()` returns ≥ 20 valid
   cases meeting the floor (write `test_manifest_meets_composition_floor` as an
   xfail-until-seeded or a script check — do not hard-fail CI on personal-data presence;
   the loader test must pass with a committed 2-case **fixture** manifest).
4. `.gitignore`: `data/golden/images/`; manifest tracked. Full gate.
   **CP4:** `git status` shows no personal images staged; gate green.

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test
.venv/bin/python -c "from bookscout.evalsets import load_golden; cs=load_golden(); print(len(cs), 'cases')"
.venv/bin/python scripts/promote_to_golden.py --latest 1   # skeleton appears, marked UNVERIFIED
```

### Acceptance criteria

- [ ] Schema + loader merged with fixture-based tests (CI never needs personal images).
- [ ] Promote script turns a real submission into a labeled-case skeleton in minutes.
- [ ] ≥ 20 user-verified cases exist locally meeting the composition floor (user-confirmed;
      recorded in the worklog with the per-class counts).
- [ ] Personal images provably untracked.

### Reflection (PR-specific)

- Which composition classes were hardest to source? (Feeds risk note "golden set
  unrepresentative" — record actual class counts.)
- Did labeling disagree with any past verdict the app gave? Those cases are gold — flag
  them in `notes:` for M-2's error analysis.

**Abort if:** fewer than ~12 labelable cases exist even after a user pass — surface and
re-scope the floor with the user rather than shipping a fig-leaf set.

---

## PR M-2 — Eval harness + baseline report

- **Goal / why:** turn the golden set into numbers, twice over: **offline replay** (recorded
  API JSONs through the deterministic layers — free, CI-able, catches regressions in
  merge/gating/synthesis) and **live** (real APIs — the actual system, run at phase
  boundaries). Produces the committed baseline every later PR is judged against.
- **Depends on:** M-1; F-3 (token capture → cost column). `scripts/evaluate.py` stays
  CLI-era; this is new.
- **Scope boundaries:** no threshold changes (M-3); no HTTP-layer testing (drive components
  directly); value accuracy reported but never pass/fail (A4).
- **Files:** new `scripts/evaluate_web.py`; new `data/golden/recordings/` (tracked JSON);
  new `docs/metrics/`; modify `Makefile` (`eval-offline`, `eval-live`); new
  `tests/test_evaluate_web.py` (fixture smoke).

### Work breakdown

1. Recording format: per case, `recordings/<case-id>/image-<n>.extraction.json`
   (`ExtractionResult` dump) + `judgment.json` (`SearchJudgment` dump) + `meta.json`
   (model ids, date, prompt/schema versions).
   **CP1:** format documented at the top of `evaluate_web.py`; round-trip helper tested.
2. Runner: for each case, obtain per-image extractions (recordings in `--offline`; provider
   calls in `--live`, writing recordings) → `merge_with_provenance` → `spotted_elements` →
   `resolve()` (live) or recorded judgment (offline) → `build_response`. Compare to
   `expected` with normalized field comparison (case/punctuation-insensitive; year exact).
   Volatile keys excluded from determinism checks: `timing_ms`, ids, dates (A2).
   **CP2:** offline run over the 2-case fixture set passes in tests, no network (assert via
   a provider fake that would raise).
3. Report sections (write `docs/metrics/eval-YYYY-MM-DD.md`): field accuracy
   (title/author/publisher/year) · verdict accuracy (`is_first_edition`, `first_printing`)
   · **gating correctness** (every `cover_only` case: confidence ≤ 0.4, null edition claims
   — §4 invariant made executable; any violation = run failure) · calibration table
   (confidence buckets 0–0.4/0.4–0.6/0.6–0.8/0.8–1.0 vs correctness) · resolution-path
   distribution · tokens + est. cost (rates live in one dict at the top of the script).
   **CP3:** fixture-run report contains all sections; a synthetic gating violation is
   reported as failure (test).
4. `Makefile`: `eval-offline` (no key needed, fails loudly if recordings missing) and
   `eval-live` (requires explicit `CONFIRM_SPEND=1` env to run).
   **CP4:** `make eval-offline` green from a fresh checkout using committed fixture
   recordings.
5. **First live baseline** (user-present moment, costs tokens): run
   `CONFIRM_SPEND=1 make eval-live` over the full golden set; commit recordings + the
   report as `docs/metrics/baseline-<date>.md`; quote headline numbers in the ROADMAP
   decision log.
   **CP5:** baseline committed; offline replay of the new recordings reproduces the
   deterministic-layer results.

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test
PATH="$PWD/.venv/bin:$PATH" make eval-offline            # green, < ~10s, zero network
CONFIRM_SPEND=1 PATH="$PWD/.venv/bin:$PATH" make eval-live   # once; writes docs/metrics/
```

### Acceptance criteria

- [ ] `make eval-offline` runs green from a fresh checkout (fixture recordings committed).
- [ ] One full live baseline committed under `docs/metrics/` with all report sections.
- [ ] Gating correctness is enforced (violation fails the run).
- [ ] ROADMAP §5 playbook + plans README updated: `eval-offline` joins the PR gate from now on.
- [ ] Decision log quotes the baseline headline numbers.

### Reflection (PR-specific)

- Where does the system actually fail — extraction misreads, judge over/under-confidence,
  or gating? Rank the three with case counts; this ordering should re-prioritize Phase 3/4
  if it surprises (that's a decision-log entry).
- What did the full live run cost? Extrapolate per-phase eval budget.

**Abort if:** offline replay is not deterministic after excluding declared-volatile keys
(A2 false) — find the nondeterminism (dict ordering? set iteration?) before building more
on top.

---

## PR M-3 — Calibration pass: thresholds earn their values

- **Goal / why:** `_COVER_CONFIDENCE_CAP = 0.4` (`web/synthesize.py:14`),
  `value_confidence_threshold = 0.5` (`config.py`), and the planned 0.8 promotion bar are
  guesses; `_parse_confidence` maps words to numbers ad hoc (`search/agent.py:90–104`).
  Confront each with the baseline's calibration table — confirm or change, either way with
  data cited. Phase 4's promotion bar consumes the *calibrated* interpretation.
- **Depends on:** M-2 (baseline).
- **Scope boundaries:** analysis + at most a few constant changes. No new mechanisms, no
  schema changes. If calibration reveals something structural (e.g. confidence is
  uninformative), that's a finding for the decision log and possibly a re-spec of K-1 — not
  a heroic fix here.
- **Files:** possibly `config.py` / `synthesize.py` constants; new
  `docs/metrics/calibration-notes.md`; ROADMAP decision-log entries.

### Work breakdown

1. From the baseline report, build the calibration story: per bucket, self-reported
   confidence vs observed correctness; where do 0.4 / 0.5 / 0.8 actually sit?
   **CP1:** `calibration-notes.md` drafted with the table and a recommendation per
   threshold (keep / move / restructure), each justified by case counts.
2. Apply any constant changes; re-run `make eval-offline` (and targeted live cases if a
   change affects live behavior).
   **CP2:** eval ≥ baseline on verdict accuracy; gating correctness still 100%.
3. Record outcomes: decision-log entry per threshold ("confirmed at X because…" or "moved
   X→Y because…"); update K-1's spec in `PHASE-4-knowledge.md` if the promotion bar's
   interpretation changed.
   **CP3:** no silent thresholds remain — each named in the decision log.

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
```

### Acceptance criteria

- [ ] Every gate threshold confirmed or changed **with data cited**; decision log updated.
- [ ] `calibration-notes.md` committed; PHASE-4 spec updated if needed.
- [ ] Eval not regressed.

### Reflection (PR-specific)

- Is self-reported confidence informative at all (does correctness rise monotonically with
  it)? If weakly: write the implication for K-1/K-2 (recurrence and user confirmation must
  carry more weight) into PHASE-4 now.

**Abort if:** n/a — this PR's failure mode is "finding something big", which is success;
record it.

---

## Phase exit review (run after M-3 merges)

- [ ] Golden set ≥ 20 verified cases; baseline + calibration notes committed under
      `docs/metrics/`; `eval-offline` in the standard gate.
- [ ] ROADMAP §8 rows updated; decision log has baseline numbers + threshold decisions.
- **Reflect on the plan:** does the baseline's failure ranking (extraction vs judge vs
  gating) match Phase 3's premise that merge + publisher-blind signals are the next-best
  fixes? If extraction dominates errors instead, consider re-ordering (decision-log entry +
  user check-in). Re-read PHASE-3 and PHASE-4 entry criteria; edit them if Phase 2 learned
  something they assume wrongly.
- [ ] FEATURES.md updated (eval harness → Shipped).

## Worklog

> Append entries here per the template in [`README.md`](README.md). Newest last.
