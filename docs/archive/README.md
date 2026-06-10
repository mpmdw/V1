# Archived plans & specs

Everything in this directory is **superseded**. The single authoritative plan is
[`ROADMAP.md`](../../ROADMAP.md) at the repo root; project context for agents is in
[`CLAUDE.md`](../../CLAUDE.md).

BookScout went through three planning generations. These files are the record of the first
two (and the early drafts of the third), kept so the ideas and rationale aren't lost — **do
not build from them.**

| File | What it was | Status |
|------|-------------|--------|
| `vision-system-architecture.md` | Full-scale "Book Scout AI" vision: Mac Studio + MLX Qwen fleet, cloud-GPU layer decomposition, 3-model API review panel, PostgreSQL knowledge graph, fine-tuning flywheel. | Never implemented. Ideas selectively re-enter the roadmap (edition-keyed knowledge, verification, corpus building). |
| `vision-v7-local-first.md` | The "v7" iteration of the same vision: local pipeline does the work, API models review the processing log. | Never implemented. Its processing-log / contradiction-detection / verification ideas inform roadmap Phases 2–4. |
| `vision-v4-diagram.jsx` | React diagram component for an earlier (v4) iteration of the vision. | Never implemented. |
| `poc-cli-architecture.md` | Spec for the original CLI proof-of-concept (offline `extract → match → rules → verdict`, Qwen via MLX, 50 books / 6 publishers). | Built, then superseded by the web app. The CLI still exists in the tree, dormant; its rules engine returns to the live path in roadmap Phase 3. |
| `plan-development-cli.md` | Phase plan for building the CLI POC. | Obsolete tombstone (was already a pointer). |
| `plan-learning-and-logging.md` | Four-thread plan: richer logging, the cover-confidence fix, a learning backend, image storage. | Shipped in pieces (PR-1, PR-3a, PR-3b); the rest is folded into the roadmap. Kept for the cover-bug diagnosis and Phase-1 rationale. |

## Why the pivots happened (short version)

1. **Vision → CLI POC:** the vision assumed hardware (512 GB Mac Studio) and models that made
   sense to *validate* cheaply first. The POC tested the core hypothesis — structured
   extraction + per-publisher rules beats naive VLM guessing — on a small corpus.
2. **CLI POC → web app:** a hardcoded 50-book database can never cover "whatever book is on
   the shelf." Swapping the matcher for a Claude web-search judgment made the system work on
   (more or less) any book immediately, and produced sourced, confidence-scored verdicts. The
   POC's rule-based insight wasn't discarded — it is scheduled to return as the deterministic
   layer (roadmap Phase 3) and the knowledge DB (Phase 4) that make the system progressively
   cheaper and less search-dependent.

Decisions going forward are recorded in the roadmap's **Decision log** so future pivots leave
a trail instead of a pile of contradictory specs.
