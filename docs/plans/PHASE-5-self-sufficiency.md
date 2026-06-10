# Phase 5 — Self-sufficiency: rules that answer, a durable corpus, a local provider

> Plan of record: [`../../ROADMAP.md`](../../ROADMAP.md) (status: §8 · invariants: §4).
> Execution protocol: [`README.md`](README.md). PRs: **S-1**, **S-2** (independent of each
> other), then **S-3** behind decision point **DP-2**.
>
> ⚠️ **Spec maturity:** S-1/S-3 are deliberately lighter-specced than earlier phases — their
> details depend on Phase 2–4 measurements. Firm them up at phase entry (see DP-2 protocol)
> rather than inventing numbers now. S-2 is fully specced.

## Mission

The north-star payoff: most library books resolve with no API key — knowledge + publisher
rules answer locally, online search becomes the explicit fallback, and the photo corpus is
durable enough to support any future local-model work. Everything here is gated on the
measurements the earlier phases produced; nothing ships on vibes.

## Entry criteria

```bash
git checkout main && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
ls docs/metrics/ | tail -3   # Phase-4 exit live eval exists (knowledge-path share measured)
# ROADMAP §8: K-1..K-3 merged; PHASE-4 exit review's "proposed DP-2 thresholds" drafted.
```

## Assumptions & plan risks

- **A1:** Rules-path precision can match online precision *on the cases it covers* —
  plausible because rules only fire on resolved publishers with sourced eras (D-2), but
  unproven until S-1's eval. The flag stays off until proven.
- **A2:** The local vision backend (`transformers`/`mlx` in `models/vlm_client.py`) can run
  on the user's hardware with acceptable extraction quality. *Falsify early in S-3:* run
  the golden set's extraction stage through the local backend and compare field accuracy to
  recorded Claude extractions — **before** building the judge side.
- **A3:** Knowledge + rules coverage keeps growing through normal use (every scan promotes
  / recurs). If real usage is too thin to grow coverage, DP-2's thresholds may never trip —
  that's a legitimate "stay online-first" outcome, not a failure to force.

---

## PR S-1 — Rules as a resolution step *(flag-gated on measured precision)*

- **Goal / why:** fill `resolve()` step 2 (`web/resolve.py:30–35` stub): when the work is
  already known (knowledge hit supplies publisher/year) and that publisher-era's rules are
  decisive on the observed signals, answer the **printing** question without searching.
- **Depends on:** D-2 (rules as signals), K-2 (work identification source), M-2 (the gate).
- **Scope boundaries:** rules answer *printing/edition-statement* questions only — value
  always comes from knowledge or online; cases without a knowledge-known work never resolve
  by rules (no work guessing); ships **default-off** behind `BOOKSCOUT_RULES_RESOLVE`.
- **Files:** modify `src/bookscout/web/resolve.py` (step 2), `src/bookscout/web/signals.py`
  (decisiveness predicate), `config.py` (flag, default `False`); extend
  `tests/test_signals.py`, `tests/test_knowledge.py`.

### Work breakdown

1. Define "decisive" in `signals.py`: all era rules applicable to the observed signals
   evaluated, none unknown/missing, and outcomes consistent (e.g. number line present +
   rule covers it + edition statement requirement checkable). Conservative by construction
   — partial evidence is not decisive.
   **CP1:** predicate unit tests: decisive pass / decisive fail / partial-evidence →
   not-decisive.
2. `resolve()` step 2 (only when the flag is on): knowledge work-hit + decisive rules →
   build judgment (printing verdict from rules; value from the knowledge row if servable,
   else withheld), `resolution_path="rules"`.
   **CP2:** flag-off → byte-identical behavior (test against recorded response); flag-on
   fake test resolves a decisive case without the judge.
3. **Precision eval (the gate):** run the live/replay eval with the flag on; on every
   golden case where rules answered, compare to ground truth. Required: rules-path
   precision ≥ online baseline on the covered subset.
   **CP3:** numbers recorded in `docs/metrics/`; decision-log entry states them and the
   default-on/off decision.
4. Default flip only if CP3 passed **and** the user agrees (decision log).

### Acceptance criteria

- [ ] Flag off → byte-identical behavior (test-proven).
- [ ] Flag on → covered cases skip search; precision measured ≥ online baseline on the
      covered subset; numbers in the decision log.
- [ ] Rules never answer value; never answer without a knowledge-known work.

### Reflection (PR-specific)

- Coverage: what % of golden + recent real scans were rules-resolvable? (Feeds DP-2.)
- Any decisive-but-wrong case? That's a rule-data bug — file it against D-2's data with the
  source that disproves it.

**Abort if:** precision on covered cases < baseline and no data fix explains it — leave the
flag off, record findings, and let DP-2 reflect reality.

---

## PR S-2 — Image-link junction + corpus export

- **Goal / why:** `images.sha256` is the PK and re-uploads `COALESCE`-overwrite
  `submission_id`/`session_id` (`store/db.py:188–196`) — the same photo in two submissions
  keeps only the latest link, silently degrading the dataset the image store exists to
  build. Fix the association model (content identity ≠ usage event) and export the corpus.
- **Depends on:** none in this phase (could run any time after PR-3a; scheduled here to
  ride with the corpus need).
- **Scope boundaries:** `images` table and its columns stay (legacy semantics preserved —
  §4); no ML, no embeddings; export is a script, not an endpoint.
- **Files:** modify `src/bookscout/store/db.py` (`image_links` table, append-only
  `save_image_link`, backfill helper from existing `images` rows), `web/app.py` (write a
  link per stored image alongside the legacy `save_image` call, `app.py:189–194`); new
  `scripts/export_corpus.py` → `data/exports/corpus.jsonl`; modify `.gitignore`
  (`data/exports/`); extend `tests/test_image_store.py`.

### Work breakdown

1. `image_links(id PK, sha256, submission_id, session_id, image_type, created_at)` +
   append-only writer + backfill (one link row per existing `images` row).
   **CP1:** store tests: same sha256 in two submissions → two link rows; legacy `images`
   row still upserts exactly as before.
2. Wire `web/app.py` to write links in the same loop that calls `save_image`; failures
   best-effort like the rest of persistence.
   **CP2:** end-to-end fake test: re-upload across two submissions → two links, one image
   row, legacy columns show the latest (unchanged semantics).
3. `export_corpus.py`: join links → images → submissions (extraction/spotted/response
   JSONs) → corrections (K-3) into one JSONL line per (image, submission) pair; flags for
   `--since` and `--only-confirmed`.
   **CP3:** export over a fixture DB matches a golden JSONL in tests; run once on the real
   DB and eyeball a line.
4. Full gate + eval.
   **CP4:** green; backfill run once on the real DB (record row counts in the worklog).

### Acceptance criteria

- [ ] Same image in N submissions → N link rows; legacy `images` behavior untouched.
- [ ] Backfill executed; counts logged.
- [ ] `corpus.jsonl` joins image ↔ fields ↔ verdict ↔ corrections; export deterministic for
      a fixed DB.

### Reflection (PR-specific)

- How many historical links did the COALESCE behavior actually lose (backfill can't recover
  them — count re-uploaded shas vs link rows)? Worklog the number; it justifies (or
  embarrasses) this PR's scheduling.

**Abort if:** n/a — this is self-contained; if the join surprises (orphans), record and
proceed with documented gaps.

---

## DP-2 — Decision point: LocalProvider entry criteria (run before S-3)

Set the **numbers** from data, don't guess. Procedure:

1. Pull from `docs/metrics/`: trailing knowledge+rules path share (Phase-4 exit eval +
   S-1's coverage), offline verdict accuracy vs online baseline, local vision extraction
   accuracy (A2 probe).
2. Propose thresholds in the form: "S-3 starts when knowledge+rules resolve ≥ X% of golden
   + last-N real scans AND local-extraction field accuracy is within Y points of Claude's"
   — with X/Y argued from the data in a short memo (worklog).
3. **Ask the user**; record the agreed numbers in the ROADMAP decision log. If the data
   says "not yet" (A3), the honest outcome is to pause Phase 5 here and let usage grow the
   DB — say so.

## PR S-3 — LocalProvider *(entry-gated by DP-2)*

- **Goal / why:** the payoff — resolve most library books with no API key, behind the seam
  F-1 wired.
- **Depends on:** F-1, K-2, S-1, M-2; DP-2 agreed.
- **Scope boundaries:** embeddings / visual-similarity stay out (post-S-3 backlog);
  online fallback remains when a key is present; degraded-but-honest (§4) when nothing
  resolves and no key exists.
- **Files (expected — firm up at DP-2):** new `LocalProvider` in
  `src/bookscout/models/provider.py` (or sibling module): `supports_web_search=False`;
  `extract` via the existing `transformers`/`mlx` backends (`models/vlm_client.py` —
  note `mlx` currently raises "not implemented"; pick the backend A2 validated);
  `judge` = knowledge + rules adapter with explicit online fallback hook; selection via
  `BOOKSCOUT_PROVIDER=local` (F-1's hook). Tests mirror `tests/test_provider.py`.

### Work breakdown (skeleton — finalize at DP-2)

1. A2 probe formally recorded (local extraction vs recorded Claude on golden) — this is
   the go/no-go evidence.
   **CP1:** comparison table in `docs/metrics/`.
2. `LocalProvider.extract` on the validated backend; capabilities honest
   (`supports_web_search=False`).
   **CP2:** provider tests; selection works with zero `web/app.py` changes.
3. `LocalProvider.judge`: knowledge (K-2 semantics) + rules (S-1 predicate); no hit + no
   key → honest "can't confirm edition" response with suggestions (existing degrade path).
   **CP3:** with a `recurring` knowledge hit: zero network calls end-to-end (assert via a
   socket-blocking test fixture or httpx transport fake).
4. Full gate + offline eval + a local-mode golden run committed to `docs/metrics/`.
   **CP4:** numbers vs the DP-2 thresholds; decision-log entry on the outcome.

### Acceptance criteria

- [ ] `BOOKSCOUT_PROVIDER=local` selects it by env var alone (no `web/app.py` edits).
- [ ] Knowledge-hit scans make zero network calls (test-proven).
- [ ] No-resolution scans degrade honestly per §4.
- [ ] Local-mode eval committed; DP-2 thresholds met (or the gap recorded and the PR
      paused — that is an acceptable outcome).

### Reflection (PR-specific)

- Where does local-first actually break (extraction quality, key normalization, rules
  coverage)? Rank with case counts — this defines the post-S-3 backlog (embeddings/visual
  similarity finally earn consideration, or don't).

**Abort if:** DP-2 thresholds aren't met at CP1/CP4 — pausing with data is the designed
outcome, not a failure.

---

## Phase exit review (run when S-1..S-3 conclude — including a deliberate pause)

- [ ] ROADMAP §8 final states recorded (including "paused at DP-2" if so).
- [ ] `docs/metrics/` tells the whole story: baseline → knowledge shift → rules precision →
      local-mode comparison.
- **Reflect on the plan:** with Phase 5 concluded, the original north stars are either
  delivered or measured-and-paused. Write a closing decision-log entry summarizing: % of
  scans resolving offline, cost per scan vs the Phase-2 baseline, and the top 3 candidate
  directions (from FEATURES.md backlog + S-3 reflection) — for the user to choose what's
  next.
- [ ] FEATURES.md fully reconciled (shipped/paused/backlog).

## Worklog

> Append entries here per the template in [`README.md`](README.md). Newest last.
