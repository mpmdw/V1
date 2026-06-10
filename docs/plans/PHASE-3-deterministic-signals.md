# Phase 3 — Deterministic intelligence: evidence-aware merge + publisher-aware signals

> Plan of record: [`../../ROADMAP.md`](../../ROADMAP.md) (status: §8 · invariants: §4).
> Execution protocol: [`README.md`](README.md). PRs in order: **D-1 → D-2**, then decision
> point **DP-1**.

## Mission

Make the deterministic layer worthy of the trust the architecture places in it. Two defects:

1. **The merge fights the product's flagship flow.** `merge_with_provenance` is
   first-non-empty-wins with the session seed prepended (`web/spotting.py:50–56`,
   `web/app.py:139`): the *earliest* reading of a field permanently beats every later one,
   and photo disagreements vanish silently. The copyright page you were told to add can
   never override a publisher misread from the cover. (D-1)
2. **The signals are publisher-blind in a publisher-specific domain.** `number_line_signal`
   (`web/spotting.py:104–116`) asserts "lowest number ≠ 1 → later printing" as fact — wrong
   for Random House (firsts can show a line starting at 2 alongside "First Edition") — and
   that note anchors the judge via the prompt. The dormant `rules/engine.py` already
   evaluates per-publisher era rules against the same `BookExtraction`. (D-2)

Signals only — nothing in this phase answers a scan without the judge (that's S-1, gated on
measured precision).

## Entry criteria

```bash
git checkout main && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
ls docs/metrics/baseline-*.md     # M-2 baseline exists — D-1/D-2 are judged against it
```

## Assumptions & plan risks

- **A1:** `image_type` classification is reliable enough to drive merge preference.
  *Check:* M-2 baseline's per-case `expected_image_type` vs observed. If misclassification
  is common, D-1's tier preference needs the raw-text fallback (`has_edition_evidence`,
  `spotting.py:81–90`) given more weight — record what you do.
- **A2:** The dormant rules engine's behavior is preserved by its existing tests
  (`tests/test_rules.py`); reusing it is a port, not a rewrite. *Falsify by:* reading
  `rules/engine.py` (90 lines) before D-2 step 1.
- **A3:** Publisher-rule data added in D-2 can be **sourced** (bibliographies, dealer
  references). An unsourced rule is worse than no rule — it asserts falsehoods
  deterministically. Every rule row carries its source in `description`/notes.
- **A4:** Existing merge-order tests encode the *old* semantics and will need deliberate
  updates in D-1 — changed tests are expected and must each be justified in the worklog,
  not silently rewritten.

---

## PR D-1 — Evidence-aware merge + conflict tracking

- **Goal / why:** prefer evidence over arrival order; record disagreements instead of
  discarding them. "Add the copyright page" must actually upgrade fields.
- **Depends on:** M-2 (eval gate proves no regression).
- **Scope boundaries:** no per-field model confidence (extraction schema doesn't carry it;
  out of scope until a real need is measured); no UI redesign (a caveat line suffices);
  single-photo behavior byte-identical.
- **Files:** modify `src/bookscout/web/spotting.py` (merge v2), `web/app.py` (session state
  pass-through), `store/db.py` (sessions JSON gains additive `field_sources` — no schema
  change), `web/synthesize.py` (conflict caveat) + `build_analysis_log`
  (`analysis_log.conflicts`); extend `tests/test_spotting.py`, `tests/test_sessions.py`.

### Work breakdown

1. Define the tier map in `spotting.py` (module-level, documented):
   - edition fields (`edition_statement`, `printing_statement`, `number_line`,
     `number_line_first_digit`, `limitation_statement`): `EDITION_EVIDENCE_TYPES` photos >
     everything else;
   - `title`/`author`: `title_page` > `cover` > other;
   - `publisher`/`year`/`copyright_year`/`publisher_location`/`price`: copyright/title page
     > cover > other.
   Within a tier: first-non-empty (today's rule) breaks ties.
   **CP1:** pure-function unit tests for the tier comparator pass.
2. Rewrite the merge as two passes: collect all candidate values per field with
   (index, image_type, value), pick by tier, and record conflicts —
   `{field, kept, kept_from, discarded: [{value, from}]}` whenever differing non-empty
   normalized values exist. Return shape: keep `merge_with_provenance(extractions) ->
   (merged, provenance)` signature; expose conflicts via a third element in a new function
   (`merge_v2`) and keep the old two-tuple wrapper delegating to it, so existing callers and
   `merge_extractions` (`spotting.py:71–78`) stay source-compatible.
   **CP2:** `test_copyright_page_publisher_beats_cover_regardless_of_order` (both orders),
   `test_conflicting_titles_recorded_with_sources`,
   `test_single_photo_merge_byte_identical` pass.
3. Sessions: persist per-field source `image_type` alongside the merged extraction
   (additive `field_sources` key in the session JSON written at `app.py:146–148`); on load,
   a legacy session without it is treated as **lowest tier** — so a new copyright page can
   override a seeded cover field (the fix). The seed no longer auto-wins by being index 0.
   **CP3:** `test_followup_copyright_page_overrides_seeded_cover_field`,
   `test_legacy_session_json_still_loads` pass.
4. Surface: `analysis_log.conflicts` (additive); `build_response` adds one caveat when an
   **edition field** conflicted ("Photos disagreed on <field>; used the copyright-page
   reading."). Update A4-affected legacy tests deliberately, one justification each.
   **CP4:** full gate + `make eval-offline` ≥ baseline (deterministic layers changed — this
   is exactly what replay exists to check).

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
# Live smoke (sessions): upload a cover; then a copyright page whose publisher reads
# differently → merged result uses the copyright-page value; analysis_log.conflicts shows
# the discard; caveat present.
```

### Acceptance criteria

- [ ] Cross-tier override works in both upload orders and across session follow-ups.
- [ ] Conflicts recorded in `analysis_log`; edition-field conflicts produce a caveat.
- [ ] Single-photo scans byte-identical; legacy sessions load.
- [ ] `make eval-offline` ≥ baseline; every changed legacy test justified in the worklog.

### Reflection (PR-specific)

- How often did conflicts actually occur on the golden set replay? (If ~never, the caveat
  copy can stay terse; if common, extraction quality is the real issue — note for the
  Phase 2 failure ranking.)
- Did the tier map need exceptions (A1)? Which fields?

**Abort if:** tier preference can't be made deterministic and explainable per field (the
merge must stay auditable — a scoring soup is worse than the current rule).

---

## PR D-2 — Publisher-aware signals: revive the rules engine

- **Goal / why:** stop asserting publisher-blind heuristics as fact; route per-publisher
  era rules (the founding insight, already coded in `rules/engine.py` against the shared
  `BookExtraction`) into `spotted_elements` — which feeds both the UI and the judge prompt
  (`search/agent.py:75–80`). Fix the Random House trap concretely.
- **Depends on:** D-1; M-2.
- **Scope boundaries:** **signals, not verdicts** — `resolve()` step 2 stays a stub (S-1).
  No new rule *types* unless a sourced publisher requires one. OpenRouter parity untouched.
- **Files:** new `src/bookscout/web/signals.py`; modify `web/spotting.py`
  (`number_line_signal` gains optional publisher-rule context + hedged default wording),
  `data/publishers.json` (Random House + sourced era rules), maybe `data/loader.py`
  (era lookup helper already exists: `get_era_rules`); extend `tests/test_spotting.py`;
  new `tests/test_signals.py`.

### Work breakdown

1. Read the dormant pieces first (A2): `rules/engine.py`, `rules/schemas.py`,
   `data/loader.py`, `matching/matcher.py` alias resolution, `data/publishers.json` shape.
   **CP1:** worklog note: what's reusable as-is vs needs lifting (expected: alias resolution
   lifted into `signals.py`; engine called as-is).
2. `signals.py`: `resolve_publisher(name: str|None) -> publisher_id|None` (alias match,
   conservative fuzzy threshold — prefer a miss over a wrong publisher) and
   `rule_signals(ext: BookExtraction) -> list[RuleResult]` calling `get_era_rules` +
   `rules/engine.py` when publisher+year resolve to a known era.
   **CP2:** `tests/test_signals.py` green: known publisher+era → outcomes; unknown → empty;
   near-miss alias does NOT resolve.
3. Data: add Random House to `data/publishers.json` with sourced era rules (the
   number-line-starts-at-2-with-"First Edition" era), citing the source in the rule
   `description`. Extend other publishers only where a source is in hand (A3).
   **CP3:** loader round-trips; rule fires on a fixture RH extraction.
4. Wire into spotting: `spotted_elements` appends rule outcomes (element: "Publisher rule",
   value: pass/fail + rule description). `number_line_signal` becomes context-aware: when a
   resolved publisher-era rule covers the number line, its verdict wins the note; when no
   publisher resolves, the note **hedges**: "for most publishers a line missing 1 indicates
   a later printing; some (e.g. Random House) differ — publisher-specific check not
   available."
   **CP4:** `test_rh_number_line_starting_at_2_not_asserted_later_printing`,
   `test_unknown_publisher_number_line_note_hedges`,
   `test_known_publisher_rules_appear_in_spotted_elements` pass; existing Putnam/Gnome CLI
   rule tests untouched and green.
5. Full gate + eval.
   **CP5:** `make eval-offline` ≥ baseline. If the golden set has an RH case, verdict
   accuracy should not regress and the misleading-anchor case should improve; if it has no
   RH case, add one to the wishlist in the worklog (M-1 growth).

### Validation runbook

```bash
PATH="$PWD/.venv/bin:$PATH" make format && PATH="$PWD/.venv/bin:$PATH" make lint && PATH="$PWD/.venv/bin:$PATH" make test && PATH="$PWD/.venv/bin:$PATH" make eval-offline
# Live smoke: scan (or fixture-replay) a Random House first → spotted elements show the
# publisher rule; no "indicates a later printing" assertion; judge prompt (analysis_log /
# debug) carries the corrected signal.
```

### Acceptance criteria

- [ ] No deterministic note asserts something false for any publisher in `data/publishers.json`.
- [ ] Rule outcomes appear in `spotted_elements` (hence UI + judge prompt) with sources in
      the data.
- [ ] Unknown publishers get hedged number-line wording.
- [ ] Eval ≥ baseline; dormant-path tests still green.

### Reflection (PR-specific)

- Which golden cases had a resolvable publisher? (Coverage % of the rules layer — sets
  expectations for S-1's reach.)
- Any rule that *fired wrongly*? That's a data bug — fix or remove before merge; rules
  asserting falsehoods are this PR's cardinal sin.

**Abort if:** publisher resolution can't be made conservative enough (wrong-publisher rule
hits on golden replay) — ship the hedged wording alone and respec the resolution step.

---

## DP-1 — Decision point: the dormant CLI's fate (run after D-2 merges)

With `rules/` + `data/` serving the live path, decide what happens to `matching/`,
`verdict/`, `pipeline.py`, `cli.py`, `scripts/evaluate.py` (CLI-era).

Procedure: write a short options memo in the worklog — (a) keep dormant (status quo: 87-test
suite keeps covering them; zero work), (b) retire to `docs/archive/` + delete code (smaller
tree; loses `bookscout health`/`identify`), (c) revive CLI as a thin wrapper over the web
pipeline (work; questionable value). Recommend one, **ask the user**, record the choice in
the ROADMAP decision log, and only then act. Functionality preservation (§4) means (b)
requires an explicit user yes.

---

## Phase exit review (run after D-2 + DP-1)

- [ ] D-1, D-2 merged; gate + eval green; ROADMAP §8 updated; DP-1 decided and logged.
- [ ] Live-smoke evidence in the worklog: a session where the copyright page overrode a
      cover misread; an RH-style case with corrected signal.
- **Reflect on the plan:** Phase 4 assumes merged extractions are now clean enough to key a
  knowledge DB (K-1 normalizes `title|author|publisher|year` into `edition_key`). Given
  D-1's conflict data: how often would a conflict have changed the key? If often, K-1 needs
  a guard (don't promote when key fields conflicted) — add it to PHASE-4 now and note the
  edit.
- [ ] FEATURES.md updated (evidence-aware merge, publisher rules → Shipped).

## Worklog

> Append entries here per the template in [`README.md`](README.md). Newest last.
