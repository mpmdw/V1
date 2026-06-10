# Execution plans — start here when told "work on Phase N" or "work on feature X"

This directory is the **execution layer** of BookScout's planning:

| Layer | Doc | Owns |
|-------|-----|------|
| Direction | [`../../ROADMAP.md`](../../ROADMAP.md) | North stars, locked decisions, §4 functionality-preservation invariants, §8 **status table** (the only status source), §9 decision log |
| Execution | `PHASE-1` … `PHASE-5` docs here | Per-PR specs: scope, work breakdown with checkpoints, validation runbooks, acceptance criteria, reflection prompts, worklogs |
| Catalog | [`FEATURES.md`](FEATURES.md) | Every shipped / planned / backlog / rejected feature, with stable IDs |
| History | [`../archive/`](../archive/README.md) | Superseded specs. Never build from these. |

Phase docs are subordinate to the ROADMAP: if they ever disagree, the ROADMAP wins and the
disagreement is a bug — fix the phase doc in your PR and note it in the worklog.

---

## Protocol: "work on Phase N"

1. Open `PHASE-N-*.md`. Read its **Mission**, **Entry criteria**, and **Assumptions & plan
   risks** sections first.
2. Check ROADMAP §8 for the next unstarted PR in that phase (status lives there, nowhere
   else). Verify the PR's **Depends on** items are merged to `main`.
3. Verify entry criteria with the commands given in the phase doc. If any fail, stop and
   surface — don't improvise around a gate.
4. Execute that one PR via the **PR execution loop** below. One PR per branch per session
   unless told otherwise.
5. After the last PR of a phase, run the phase doc's **Phase exit review** and write its
   worklog entry before declaring the phase done.

## Protocol: "work on feature X"

1. Look X up in [`FEATURES.md`](FEATURES.md) (by ID or name).
2. **Planned** (has a PR id like `F-2`, `K-1`): go to its phase doc and follow
   "work on Phase N" for that PR — including its dependency checks. Don't build a scheduled
   feature out of order without recording why (decision log).
3. **Backlog** (`B-#`): it has no spec yet. Follow the **scheduling protocol** in
   FEATURES.md: draft a PR spec from the template below, propose where it slots, get the
   user's go-ahead, add a decision-log entry, then execute.
4. **Rejected/superseded**: don't build it; point the user to the catalog entry and ask.

---

## The PR execution loop

Every PR in every phase doc follows this loop. The phase doc supplies the content
(steps/checkpoints/validation); this is the order of operations.

1. **Orient.** Read the PR spec top to bottom. Read ROADMAP §4 (invariants). Skim the files
   the spec names — verify the cited line numbers still match reality (code moves; specs
   rot). If the spec is materially stale, update it first and note it in the worklog.
2. **Preflight.** `git status` clean; on `main` and up to date; dependencies merged; entry
   criteria pass; environment works (see notes below).
3. **Branch.** `git checkout -b <pr-id-kebab-name>` (e.g. `f2-event-loop`).
4. **Work the breakdown.** Execute the spec's numbered steps **in order**. Each step ends at
   a **checkpoint (CP)** — a verifiable state with a command to prove it. Don't proceed past
   a failing checkpoint; fix or abort.
5. **Validate.** Run the PR's **validation runbook** end to end (gate + targeted checks +
   live smoke when the request path changed). The gate is:
   `make format && make lint && make test` (and `make eval-offline` once M-2 exists).
6. **Reflect** (required, not optional). Answer the **standard reflection questions** below
   plus the PR-specific ones in the spec. If any answer changes the plan, that's a
   decision-log entry, not a silent deviation.
7. **Record.** Update ROADMAP §8 (status), append the PR's **worklog entry** (template
   below) to the bottom of the phase doc, add decision-log entries if reflection produced
   any, and tick the acceptance boxes in the phase doc.
8. **Done = all of:** acceptance criteria checked · gate green · §4 invariants intact ·
   worklog written · status table updated. Then commit (message style: `<PR-id>: <what>`,
   body explains why; end with the Co-Authored-By trailer if an agent wrote it) and merge or
   hand off for review per the user's preference.

### Standard reflection questions (answer in every worklog entry)

- **R1 — Scope:** did I build anything the spec didn't ask for, or skip anything it did?
- **R2 — Invariants:** which §4 invariants did this PR come closest to breaking, and what
  proves they held? (Name the test/command.)
- **R3 — Surprises:** what did the code/data teach me that the plan didn't know? Does any
  of it warrant a decision-log entry or a spec fix in a later phase doc?
- **R4 — Next premise:** does the next PR's premise still hold after my change? (Read its
  Goal/Depends; say "holds" or what changed.)
- **R5 — Cost/risk:** anything observed about tokens, latency, rate limits, or flaky tests
  worth recording for the measurement phase?

### Worklog entry template (append to the phase doc's Worklog section)

```markdown
### <PR-id> — <date> — <merged|abandoned>
- Shipped: <1-2 lines>
- Deviations from spec: <none | list>
- R1..R5: <one line each; "nothing notable" is acceptable for at most two of them>
- Follow-ups filed: <decision-log entries / spec edits / FEATURES.md changes | none>
```

### Abort protocol

Abort (don't force-merge) when: an acceptance criterion is unreachable as specced · a
checkpoint keeps failing for reasons outside the PR's scope · the spec's premise turned out
false (e.g. the code it modifies no longer exists) · or completing it would break a §4
invariant. On abort: leave the branch unmerged, write a worklog entry marked `abandoned`
with what you learned, and surface to the user with a concrete recommendation. A clean abort
with a good worklog is a successful outcome; a forced merge is not.

---

## Environment notes (read once per session)

- **Venv PATH:** the Makefile calls bare `ruff`/`pytest`. If they're not on PATH:
  `PATH="$PWD/.venv/bin:$PATH" make format lint test` — or activate `.venv` first.
- **Live smokes** need `ANTHROPIC_API_KEY` (in `.env`) and cost real tokens; offline tests
  must never need a key. `--live` eval runs are explicit and deliberate (see M-2).
- **macOS Desktop access:** this project lives on an iCloud-synced Desktop. One session saw
  macOS progressively deny ALL access to pre-existing files (EPERM on read/write/rename,
  even unsandboxed) while new-file creation kept working. **Early-check each session:**
  `touch README.md` — if it fails, stop and tell the user (System Settings → Privacy &
  Security → Files and Folders / Full Disk Access, or un-evict the folder). Workaround if
  mid-flight: stage replacements as new files + an apply script.
- **Rate limit:** Anthropic 30k input-tokens/min. Multi-image live smokes can trip it; the
  429 retry handles one bounce. Keep `extract_concurrency` modest (see F-2).
- **Branch state:** check `git log --oneline origin/main..main` — local `main` may be ahead
  of origin (pushing is user-initiated in this repo).

---

## PR spec template (for scheduling backlog features or new work)

Copy into the relevant phase doc (or a new `PHASE-B-backlog.md` section), fill every field —
"n/a" must be argued, not assumed:

```markdown
#### PR <id> — <title>

- **Goal / why:** <user-visible or structural value; why now>
- **Depends on:** <merged PRs / entry criteria>
- **Scope boundaries:** <what this PR deliberately does NOT do>
- **Files:** <new/modified, with paths>
- **Implementation notes:** <grounded in current code — cite file:line for every claim>
- **Work breakdown:**
  1. <step> → **CP1:** <verifiable state + command>
  2. …
- **Tests to add:** <names following test_<what>_<condition>_<expected>>
- **Validation runbook:** <exact commands + expected output; live smoke steps if request path>
- **Acceptance criteria:** <checkboxes; each independently checkable>
- **Reflection (PR-specific):** <1-3 questions beyond R1-R5>
- **Abort if:** <conditions>
```
