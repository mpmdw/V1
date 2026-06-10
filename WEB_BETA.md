# BookScout Web Beta

A minimal web app: upload photo(s) of a book, get back what the page shows plus a
web-researched, **sourced** judgment of the edition/printing and (when confident) value.

**One key for everything:** by default Claude both reads the page and does the web-search
research, so you only set `ANTHROPIC_API_KEY`.

## How it works
```
Browser (upload images) → /api/identify
  → Claude vision reads each page → fields          [models/vlm_client.py, extraction/]
  → merge + deterministic "spotted elements"        [web/spotting.py]
  → insufficient? → return "not enough to go on"
  → resolve cheapest-first (today: online search)    [web/resolve.py]
  → Claude web-search agent → sourced judgment      [search/agent.py]
  → synthesize response (value gated by confidence) [web/synthesize.py]
  → persist text (SQLite) + photos (content-addressed) [store/]
```

Nothing is hardcoded per book — the search agent researches whatever it sees, so it is not
limited to the CLI's 10-book reference set. The local number-line logic uses the **minimum**
number in the line (a true first shows a 1), which correctly flags descending lines. Phone
photos are auto-downscaled before upload so large images don't fail. Each verdict includes an
expandable "Analysis details" audit (per-photo fields, provenance, timing).

## Run it
```bash
cd V1
# (the .venv built earlier already has the deps; or: pip install -e ".[dev]")

export ANTHROPIC_API_KEY=sk-ant-...   # reads the page AND researches value+sources

bookscout-web                         # serves http://127.0.0.1:8000
```
Open the URL, upload a photo of a copyright page, and submit.

### Is my key safe?
Yes — while it only runs on `127.0.0.1` (your Mac). The key lives in your shell / `.env`,
is read solely by the Python backend, and is **never sent to the browser or exposed to the
internet**. Key-exposure risk only arises if you later deploy this to a public server, which
this beta does not do.

## Notes / knobs (env vars, all optional)
- `BOOKSCOUT_BACKEND` = `anthropic` (default) | `openrouter` | `transformers`
- `BOOKSCOUT_MODEL_ID` — vision model that reads the page (default `claude-sonnet-4-6`).
- `BOOKSCOUT_SEARCH_PROVIDER` = `anthropic` (default, native web_search) | `openrouter` (`:online`).
- `BOOKSCOUT_VALUE_CONFIDENCE_THRESHOLD` — value is withheld below this (default 0.5).
- `BOOKSCOUT_STORE_IMAGES` — photos are kept (deduped by sha256) under `data/images/` by
  default for the future knowledge corpus; set `0` to disable. `BOOKSCOUT_IMAGE_DIR` moves it.
- `BOOKSCOUT_WEB_PORT` / `BOOKSCOUT_WEB_HOST`.

To use OpenRouter instead of Anthropic, set `BOOKSCOUT_BACKEND=openrouter`,
`BOOKSCOUT_SEARCH_PROVIDER=openrouter`, and `OPENROUTER_API_KEY`. For fully-local vision
(no key for page-reading, but no live cited values), see `.env.example`.

## Not done yet (intentionally)
- Camera capture (upload-only for now), auth, deployment/hosting.
- The knowledge DB + feedback loop (verdicts aren't yet reused across scans) — see
  `ROADMAP.md` Phases 2–4.
- Value calibration / model choice will need tuning against your real books (ROADMAP M-3).
