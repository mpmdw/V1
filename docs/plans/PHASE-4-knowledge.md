# Phase 4 — Knowledge: learn without grading your own homework

> Plan of record: [`../../ROADMAP.md`](../../ROADMAP.md) (status: §8 · invariants: §4).
> Execution protocol: [`README.md`](README.md). PRs in order: **K-1 → K-2 → K-3**.

## Mission

Turn confident online results into durable, reusable facts — the old PR-4/PR-5 redesigned
around two corrections:

1. **Edition-keyed, not work-keyed.** A work has many editions; telling them apart *is* the
   product. Knowledge rows key on `title|author|publisher|year(|country)`, with a work-level
   index for grouping only.
2. **Graded trust, because confidence + citation count is self-grading.** Both come from
   the same model call; nothing verifies the cited URLs support the claim. So:
   `verified_state ∈ {unverified → recurring → user_confirmed}` — an `unverified` fact may
   only **narrow** a search (context to verify), never answer; `recurring` needs the same
   verdict from a different submission; `user_confirmed` needs a human and is locked.

Payoff: known books stop paying for research (`resolution_path="knowledge"`), the rate-limit
pressure drops structurally, and the DB becomes the substrate Phase 5's LocalProvider needs.

## Entry criteria (hard gates — locked decision: measurement before learning)

```bash
git checkout main && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
ls docs/metrics/baseline-*.md docs/metrics/calibration-notes.md   # M-2 + M-3 done
grep -n "Calibration" ../../ROADMAP.md | head -2                  # M-3 decisions in the log
# D-1 merged (check ROADMAP §8) — knowledge captures from the conflict-aware merge.
```

## Assumptions & plan risks

- **A1:** M-3 found self-reported confidence at least weakly informative; the promotion bar
  (calibrated ≥ 0.8-equivalent + ≥ 2 sources) is a meaningful filter. *If M-3 said
  otherwise*, its PHASE-4 edit applies — recurrence and user confirmation carry the weight;
  re-read M-3's notes before starting.
- **A2:** `edition_key` normalization is stable across scans of the same book
  (extraction/judge return consistent-enough title/author/publisher/year). *Falsify by:*
  keying the golden recordings — same-book cases must collide. If they don't, normalization
  needs work before anything is served (K-2 blocks on this).
- **A3:** Conflicted key fields are rare post-D-1 (Phase 3 exit review checked); when they
  occur, K-1 skips promotion rather than learning a doubtful key.
- **A4:** SQLite uniqueness on `edition_key` + the additive-migration pattern
  (`store/db.py:67–79`) suffice — no new storage tech.

---

## PR K-1 — Edition-keyed knowledge capture with graded trust

- **Goal / why:** capture-only first: every qualifying online judgment writes/updates a
  knowledge row, with recurrence promotion and demotion-on-conflict. Serving comes in K-2 —
  splitting capture from serving lets capture soak on real scans with zero behavior risk.
- **Depends on:** M-2/M-3, D-1 (entry criteria above).
- **Scope boundaries:** **zero response changes** (capture only); no lookup/serving; no UI;
  no source-URL fetching (verification = recurrence + humans for now — a `source_check`
  hook may be a future backlog item).
- **Files:** modify `src/bookscout/store/db.py` (table + helpers); new
  `src/bookscout/knowledge/__init__.py`, `knowledge/store.py` (`edition_key()`,
  `work_key()`, `promote()`); modify `web/resolve.py` (call `promote()` after each online
  judgment), `config.py` (`knowledge_promote_confidence=0.8` *(or M-3's value)*,
  `knowledge_min_sources=2`, `knowledge_value_stale_days=180`); new `tests/test_knowledge.py`.

### Work breakdown

1. Keys: `norm(s)` = lowercase, strip punctuation, collapse whitespace;
   `edition_key = norm(title)|norm(author)|norm(publisher)|year(|norm(country) when known)`
   with literal `?` for a missing segment; `work_key = norm(title)|norm(author)`.
   **CP1:** normalization tests pass (case/punct/missing-segment); golden-recording
   keying shows same-book collisions (A2 check — record the result).
2. DB: `knowledge` table per the ROADMAP §6 schema (`edition_key` UNIQUE, `work_key`
   indexed, `verified_state` CHECK constraint, value provenance columns,
   `first_submission_id`/`last_submission_id`, timestamps) created in `init_db()`;
   read/write helpers thread `db_path`.
   **CP2:** store round-trip + constraint tests pass on `tmp_path` DBs.
3. `promote(judgment, merged, submission_id, db_path=None)`:
   - qualify: `judgment.confidence ≥ bar` AND `len(judgment.sources) ≥ min` AND no D-1
     conflict on a key field (A3) AND `judgment.error is None`;
   - new key → insert `unverified`, `evidence_count=1`;
   - existing key, **same** `is_first_edition`, **different** submission →
     `evidence_count+1`, `unverified → recurring`, refresh value fields + `value_asof`;
   - existing key, **conflicting** verdict → `unverified`: replace with newer
     (`evidence_count=1`, log warning); `recurring`: demote to `unverified` (disagreement
     means we don't know); `user_confirmed`: **never modified by model output** — log and
     leave.
   **CP3:** the six promotion-matrix tests pass (below-bar skipped · at-bar unverified ·
   recurrence promotes · conflict demotes · user_confirmed untouched · key-conflict
   skipped).
4. Wire: `resolve()` calls `promote()` after a successful online judgment
   (`web/resolve.py:58` return path) — best-effort (`try/except` + log), never failing the
   request.
   **CP4:** full gate green; an end-to-end fake-judge test shows a row appear; **response
   JSON unchanged** (assert against a recorded response).

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
# Live smoke: scan a real book → sqlite3 bookscout.db "SELECT edition_key, verified_state,
# evidence_count FROM knowledge;" shows one unverified row; scan it again → recurring.
```

### Acceptance criteria

- [ ] Confident judgments land keyed by **edition**, `unverified`.
- [ ] No row reaches `recurring` from a single submission; none reaches `user_confirmed`
      without a human; conflicts demote.
- [ ] Promotion skipped when key fields conflicted in the merge.
- [ ] Zero response/contract change (recorded-response comparison) — capture only.

### Reflection (PR-specific)

- A2 verdict: did same-book scans produce identical keys? List any normalization gaps.
- What share of golden-replay judgments qualify for promotion at the calibrated bar? (Too
  few → DB starves; too many → bar too loose. Either extreme is a decision-log entry.)

**Abort if:** A2 fails badly (same book, different keys) — fix normalization or respec the
key before any row is written; a mis-keyed knowledge DB is worse than none.

---

## PR K-2 — Resolve-before-search with graded trust

- **Goal / why:** fill `resolve()` step 1 (`web/resolve.py:25–28` stub) so known books stop
  paying for research — with the trust ladder enforced in code.
- **Depends on:** K-1 (rows exist; some `recurring` from soak).
- **Scope boundaries:** rules resolution stays a stub (S-1). No UI changes. The
  `SearchJudgment` adapter must produce the existing shape — `build_response` and the §4
  contract are untouched.
- **Files:** modify `src/bookscout/web/resolve.py` (lookup + path values),
  `knowledge/store.py` (`lookup()` + `KnowledgeHit → SearchJudgment` adapter),
  `search/agent.py` (`_build_user_prompt` accepts optional prior-knowledge context);
  extend `tests/test_knowledge.py`, `tests/test_search_agent.py`.

### Work breakdown

1. `lookup(merged) -> KnowledgeHit | None`: exact `edition_key` first; else `work_key`
   match returns candidate editions as **context-only** hit (never authoritative).
   **CP1:** lookup tests (exact hit / work-level candidates / miss) pass.
2. Serving logic in `resolve()`:
   - `recurring`/`user_confirmed` + fresh value (`value_asof` within
     `knowledge_value_stale_days`) → build judgment from the row via the adapter
     (stored sources, points, value), **no online call**, `resolution_path="knowledge"`;
   - `unverified` (or work-level candidates) → online judge runs, prompt gains a
     "previously concluded X (unverified) — verify or refute" block,
     `resolution_path="knowledge_assisted"` — this generates K-1's recurrence signal;
   - stale value on a servable row → identification from the row, online for value only
     (narrowed prompt), path `knowledge_assisted`;
   - no hit → `online` (today's behavior).
   **CP2:** `test_recurring_hit_short_circuits_online` (judge fake asserts not-called),
   `test_unverified_hit_narrows_but_searches` (prompt contains prior),
   `test_stale_value_reverifies_value_only` pass.
3. Path plumbing: `resolution_path` additive values (`knowledge`, `knowledge_assisted`)
   flow through `app.py:153` into the response + `analysis_log` untouched (they're already
   pass-through strings).
   **CP3:** end-to-end fake test: three scans of one book walk `online` →
   `knowledge_assisted` (→ recurring) → `knowledge`.
4. Full gate + eval; a **live eval run** at phase end will show the path distribution shift
   (record in metrics).
   **CP4:** `make eval-offline` ≥ baseline (offline replay paths stay `online` — recordings
   predate knowledge; assert the harness handles the new paths without special-casing).

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
# Live smoke (the money shot): scan the same book three times →
#   1st: resolution_path=online            (writes unverified)
#   2nd: resolution_path=knowledge_assisted (promotes to recurring)
#   3rd: resolution_path=knowledge          (no web search; check usage tokens ≈ vision only)
```

### Acceptance criteria

- [ ] Second-plus identification of a `recurring` book makes **no online call** (visible in
      `analysis_log` + F-3 usage).
- [ ] `unverified` knowledge never answers alone; it narrows.
- [ ] Stale values re-verify value only.
- [ ] Contract additive (`resolution_path` new values only); eval ≥ baseline.

### Reflection (PR-specific)

- Measured savings: tokens + latency for a `knowledge`-path scan vs `online` (use F-3
  numbers; record in worklog + metrics).
- Does the adapter lose anything the UI used to show (sources count, explanation quality)?
  If the knowledge-path response reads thinner, note copy improvements for K-3.

**Abort if:** the adapter can't fill the §4-required fields honestly from a row (e.g. no
stored sources) — fix K-1's capture to store what serving needs, then return.

---

## PR K-3 — Feedback loop + history UI  *(old PR-5)*

- **Goal / why:** human confirmation is the only signal that makes the DB ground truth
  rather than a model cache; corrections are the cheap version of the error-diagnosis loop
  the archived v7 vision wanted. Plus: surface history (endpoint exists, UI doesn't).
- **Depends on:** K-1 (rows to confirm), K-2 (visible payoff makes confirming worth it).
- **Scope boundaries:** single-user trust model (no auth — DP-3 territory); corrections
  edit knowledge + log to `corrections`, they do **not** retroactively rewrite past
  submissions; minimal UI (match the existing vanilla-JS style of
  `web/static/index.html` — no framework).
- **Files:** modify `web/static/index.html` (✓ / ✗ / edit control + past-scans list),
  `web/app.py` (`POST /api/feedback`), `store/db.py` (`corrections` table +
  feedback→knowledge write-through); new `tests/test_feedback.py`.

### Work breakdown

1. DB: `corrections(id PK, submission_id, field, was, corrected_to, created_at)` in
   `init_db()`; helper to apply feedback: confirm → matching knowledge row (via the
   submission's stored extraction → `edition_key`) becomes `user_confirmed` (locked);
   corrections → update row fields + append `corrections` rows + set `user_confirmed`.
   **CP1:** store tests pass, including "no matching knowledge row" (feedback on an old/
   unpromoted scan) degrading gracefully.
2. API: `POST /api/feedback {submission_id, verdict_correct: bool,
   corrections: {field: value} | null, note: str | null}` → JSON `{ok, updated_knowledge:
   bool}`; never 500s (mirror the identify handler's degrade pattern, `app.py:56–71`).
   **CP2:** endpoint tests: confirm flips + locks; corrected fact survives a later
   low-confidence model run (the K-1 never-clobber rule, now exercised end-to-end);
   unknown submission → `ok: false`, no exception.
3. UI: under the verdict, ✓ Correct / ✗ Wrong (✗ expands per-field edit inputs for
   title/author/publisher/year/is_first_edition); below the form, "Past scans" rendered
   from `GET /api/history` (id, date, title, value range). Keep it collapsible like the
   existing Sources/Analysis panels.
   **CP3:** manual UI pass (live smoke) — feedback round-trips; history renders; no
   layout breakage of existing panels.
4. Full gate + eval.
   **CP4:** green; ROADMAP §8 + FEATURES.md updated.

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
# Live smoke: scan → ✓ confirm → sqlite3 shows user_confirmed → re-scan → knowledge path
# serves the confirmed fact; then ✗-correct a field → corrections row + updated knowledge.
```

### Acceptance criteria

- [ ] One click turns a learned fact into locked ground truth; corrections are durably
      queryable in `corrections`.
- [ ] Confirmed facts demonstrably survive later contradicting model runs.
- [ ] History visible in the UI; existing UI panels unaffected.
- [ ] Feedback endpoint never returns a bare 500.

### Reflection (PR-specific)

- First real corrections: what did they correct (field histogram)? This is the error-
  analysis seed — summarize in the worklog and check it against M-2's failure ranking.

**Abort if:** mapping a submission back to its knowledge row is ambiguous in practice
(multiple rows match) — that's an A2/keying smell; surface rather than guess which row to
confirm.

---

## Phase exit review (run after K-3 merges)

- [ ] K-1..K-3 merged; gate + offline eval green; ROADMAP §8 updated.
- [ ] **Live eval re-run** committed to `docs/metrics/` — compare against baseline:
      resolution-path distribution (knowledge share > 0), verdict accuracy (must not drop),
      cost per scan (should drop on repeat books).
- [ ] The three-scan ladder (online → assisted → knowledge) demonstrated and logged.
- **Reflect on the plan:** Phase 5's S-1 premise is that rules + knowledge can answer a
  meaningful share without search; S-3's DP-2 needs numbers. From this phase's live eval:
  what's the actual knowledge-path share and the rules coverage (Phase 3 exit data)? Draft
  candidate DP-2 thresholds now in `PHASE-5-self-sufficiency.md` and mark them "proposed".
- [ ] FEATURES.md updated (knowledge DB, feedback loop, history UI → Shipped).

## Worklog

> Append entries here per the template in [`README.md`](README.md). Newest last.
