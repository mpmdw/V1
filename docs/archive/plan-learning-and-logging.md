# Plan: Richer Logging, Cover-Confidence Fix, and a Learning Backend

> ⚠️ **Superseded by [`ROADMAP.md`](../../ROADMAP.md).** Thread 2 (cover-confidence fix +
> `image_type`) **shipped** as Phase 1 (commit `df8ba87`); the remaining threads are folded into
> the roadmap's PR-3a/3b (image storage + analysis logging) and PR-4/5 (knowledge DB + feedback).
> This file is kept for history — it records the Phase 1 rationale and the cover-bug diagnosis.

---

## Background: what exists today

- Each `/api/identify` call extracts fields per image (`BookExtraction`), merges them
  (`web/spotting.py`), computes deterministic **spotted elements**, then calls the Claude
  web-search agent (`search/agent.py`) which returns a `SearchJudgment` (verdict, confidence,
  value, sources).
- Persistence (`store/db.py`): a `submissions` table already stores `extraction_json`,
  `spotted_json`, and the full `response_json` as text, plus a `sessions` table for the
  running merged extraction. **Images themselves are NOT stored** — only text.
- The response already carries `spotted_elements` and `sources`, and the UI shows a
  "What it sees" table. So we have a foundation; this plan deepens it.

---

## Thread 1 — Richer logging (what it saw, analyzed, and used)

**Goal:** make every judgment fully auditable — per-image what was read, which signals were
computed, what was sent to the agent, and which sources/signals actually drove the verdict.

**Problem today:** we store the *merged* extraction and the spotted list, but lose:
- which **individual image** each field came from (merge is first-non-empty-wins, untracked);
- the **exact prompt** sent to the search agent and its **raw** response;
- a clear split between *signals observed* vs *signals that changed the verdict*;
- per-stage **timing** and the **model/version** used.

**Proposed changes (small, mostly additive):**
1. **Per-image extraction records.** Keep each image's `BookExtraction` (not just the merge),
   tagged with a `source_image` index, so the log shows "publisher came from photo 2."
2. **Provenance on merged fields.** Extend `merge_extractions` to record, per field, which
   image index supplied it → a `field_provenance` map in the response/log.
3. **Agent transcript.** Persist the `_build_user_prompt` text, the agent's raw tool-call
   input, and the web-search citations actually returned (we already capture some of this;
   make it durable in the log).
4. **Structured `analysis_log` block** in the response and DB, e.g.:
   ```json
   {
     "images": [{"index":0,"role_guess":"cover","fields_found":["title","author"]}, ...],
     "signals": [{"element":"Number line","value":"...","used_for":"printing","weight":"strong"}],
     "agent": {"model":"claude-sonnet-4-6","prompt_chars":812,"n_searches":3,"sources_used":3},
     "timing_ms": {"extract": 15400, "search": 28700}
   }
   ```
5. **New `analysis_log_json` column** on `submissions` (or a sibling `analysis` table).
6. **UI:** a collapsible "Analysis details" `<details>` under the verdict showing the above
   (mirrors the existing Sources dropdown). Keeps the headline clean.

**Effort:** Low–Medium. No new dependencies. Reuses existing JSON-text storage pattern.

---

## Thread 2 — The British-first-edition-from-a-cover bug

**What you saw:** uploaded only the **cover** of a UK first edition (a limited 1/250), and it
concluded "English/US first edition" at **65%** — too confident for a cover alone.

**Diagnosis (grounded in the code):**
- `is_sufficient()` (`web/spotting.py:113`) returns **True if a title OR author exists** — so a
  bare cover passes the gate and proceeds straight to a full web-search verdict.
- `_build_user_prompt` (`search/agent.py:50`) sends whatever fields exist and asks the agent to
  "identify the edition/printing and value." **Nothing tells the agent it's looking at only a
  cover**, or that edition calls REQUIRE the copyright page (edition statement, number line,
  publisher imprint, limitation page). So the agent over-reaches from cover art + title.
- There's **no notion of evidence tier.** A cover (identifies the *work*) is treated the same
  as a copyright page (identifies the *edition*). Edition/printing claims should be capped when
  the copyright page hasn't been seen.
- The limitation page ("No. 1 of 250") is exactly the kind of signal we don't model yet —
  ironically the most valuable one.

**Proposed fix:**
1. **Classify each image** during extraction (add to the extractor prompt / schema):
   `image_type ∈ {cover, title_page, copyright_page, dust_jacket, limitation_page, spine, other}`.
2. **Evidence-tier gating.** Define what each claim needs:
   - *Identify the work* (title/author) → cover or title page is enough.
   - *Identify edition/printing* → REQUIRES a copyright page (or limitation page).
   - *Value a specific edition* → requires the above.
3. **Cap confidence by evidence.** If no copyright/limitation page is present, the agent must
   not exceed a low ceiling (e.g. 0.4) on edition claims, and the verdict should read
   "Looks like *Title* (cover only — can't confirm edition; add the copyright page)."
4. **Tell the agent what it's missing.** Inject into the prompt: which page types are present
   vs absent, and "do not assert edition/printing without copyright-page evidence."
5. **Model limitation pages.** Detect "No. X of Y" / "Limited to N copies" / "signed" as a
   first-class signal (often the highest-value point), and surface it.
6. This dovetails with **sessions** (already built): a cover → "add the copyright page" →
   verdict sharpens, instead of an over-confident cover guess.

**Effort:** Medium. Mostly prompt + schema + a gating function; no architecture change.

**Open question for you:** for a cover-only upload, do you want (a) a deliberately hedged
"work identified, edition unconfirmed" result, or (b) refuse an edition verdict outright until
a copyright page is added? I lean (a) with a hard confidence cap.

---

## Thread 3 — Learning from conclusive evidence

**Goal:** when a judgment is well-supported (high confidence + corroborating signals, or
user-confirmed), capture it so future identifications get faster, cheaper, and more consistent
— building toward your own publishing-info database.

**Design (skeleton first, opt-in, non-destructive):**
1. **`knowledge` table** — distilled, reusable facts keyed by `(work, edition)`:
   ```
   knowledge(
     id, work_key, title, author, publisher, year, country,
     first_edition_points TEXT,   -- the issue points that define a true first
     value_low, value_high, value_asof,
     confidence, evidence_count,  -- how many corroborating observations
     source_urls TEXT, created_at, updated_at, confirmed_by_user INTEGER
   )
   ```
2. **Promotion rule (the "learns from conclusive evidence" part).** After a judgment, write to
   `knowledge` only when it clears a bar — e.g. confidence ≥ 0.8 **and** ≥2 corroborating
   sources, **or** the user explicitly confirms. Lower-confidence runs stay in `submissions`
   only (raw history), never promoted.
3. **Feedback loop in the UI.** A "✓ Correct / ✗ Wrong / edit" control on a verdict. User
   confirmation is the strongest signal and flips `confirmed_by_user`. (This is what makes it
   genuinely *learn* rather than just cache the model.)
4. **Use the knowledge on the way in.** Before calling the (slow, token-hungry) web-search
   agent, check `knowledge` for a confident match on title+publisher+year. If found, use/merge
   it and either skip or *narrow* the web search → faster, cheaper, more consistent, and eases
   the rate-limit pressure you hit earlier.
5. **Provenance & decay.** Store `value_asof`; treat values older than N months as stale and
   re-verify. Never overwrite a user-confirmed fact with a model guess.

**Guardrails:** the model can be wrong, so auto-promoted knowledge is marked
`confirmed_by_user=0` and always shown as "learned, unverified" until you confirm it. This
prevents one confident-but-wrong run from poisoning the DB.

**Effort:** Medium (skeleton: tables + promotion + lookup) to Large (full feedback UI +
decay). I'd build the **skeleton + schema** now and defer the feedback UI to a follow-up.

---

## Thread 4 — Long-term image storage (publishing-info database)

**Goal:** keep the actual photos (not just text) so we can build a labeled corpus of
copyright/limitation pages over time — the raw material for future training, dedup, and
audit.

**Proposed skeleton (storage layer only; no ML yet):**
1. **Content-addressed image store.** Save each uploaded image to
   `data/images/<sha256>.<ext>` (dedupes identical uploads automatically). Configurable root
   via a `BOOKSCOUT_IMAGE_DIR` setting; gitignored.
2. **`images` table:**
   ```
   images(
     sha256 PRIMARY KEY, stored_path, mime, width, height, bytes,
     submission_id, session_id, image_type, created_at
   )
   ```
   Linked to the submission/session and the per-image extraction from Thread 1.
3. **Opt-in + privacy.** Default **on for local use** (it's your shelf), but behind a
   `BOOKSCOUT_STORE_IMAGES` flag so it's trivially disabled; documented clearly. Images stay
   local; nothing is uploaded anywhere beyond the model API call already happening.
4. **Retention/util:** a small `bookscout images gc` to prune orphans, and a manifest export
   (`images.jsonl`) pairing each stored image with its extracted fields + final verdict — the
   seed of the publishing-info dataset.
5. **Explicitly deferred:** any model training / embeddings / similarity search. This thread is
   *only* the durable, labeled storage that makes those possible later.

**Effort:** Medium for the skeleton (filesystem store + table + wiring). The interesting ML
work is intentionally out of scope here.

**Decision for you:** store images by default (local convenience) or off-by-default (privacy
first)? And cap total disk (e.g. auto-prune over N GB)?

---

## Suggested build order (incremental, each independently shippable)

| Step | Thread | Why first | Size |
|------|--------|-----------|------|
| 1 | **Cover-confidence fix + image_type** (T2) | Highest user-visible value; also produces `image_type`, which T1/T3/T4 all need. | M |
| 2 | **Richer logging / analysis_log** (T1) | Builds on image_type; makes everything else observable. | L–M |
| 3 | **Image storage skeleton** (T4) | Independent; unblocks the dataset. | M |
| 4 | **Knowledge table + promotion + lookup** (T3) | Depends on confident, well-logged judgments from 1–2. | M |
| 5 | **Feedback UI + knowledge use-on-input** (T3) | The actual "learning" loop; do once 1–4 are solid. | L |

I'd do **Step 1 first** as a self-contained PR (it directly fixes the bug you found), then
check in before proceeding.

---

## What I need from you before building

1. **Priorities:** all five steps, or a subset? Different order?
2. **Cover-only behavior:** hedge with a confidence cap (my recommendation) vs refuse an
   edition verdict until a copyright page is added?
3. **Image storage:** on-by-default (local) vs off-by-default (privacy)? Disk cap?
4. **Scope of "now":** build Step 1 only and review, or green-light Steps 1–3 in sequence?
