# BookScout Web Beta

A minimal web app: upload photo(s) of a book, get back what the page shows plus a
web-researched, **sourced** judgment of the edition/printing and (when confident) value.

## How it works
```
Browser (upload images) → /api/identify
  → VLM extraction per image (OpenRouter)         [models/vlm_client.py, extraction/]
  → merge + deterministic "spotted elements"      [web/spotting.py]
  → insufficient? → return "not enough to go on"
  → search agent (web search) → sourced judgment  [search/agent.py]
  → synthesize response (value gated by confidence)[web/synthesize.py]
  → persist as text (SQLite)                       [store/db.py]
```

Nothing is hardcoded per book — the search agent researches whatever it sees, so it is not
limited to the CLI's 10-book reference set. The local number-line logic uses the **minimum**
number in the line (a true first shows a 1), which correctly flags descending lines.

## Run it
```bash
cd V1
pip install -e ".[dev]"          # base deps now include fastapi/uvicorn

# 1) Vision extraction (reads the page) — needed for any result:
export OPENROUTER_API_KEY=sk-or-...

# 2) Search agent (researches edition + value). Pick ONE:
#    a) reuse OpenRouter (default, web search via ":online"):
#       (nothing more to set)
#    b) native Claude web search:
export ANTHROPIC_API_KEY=sk-ant-...
export BOOKSCOUT_SEARCH_PROVIDER=anthropic

bookscout-web                     # serves http://127.0.0.1:8000
```
Open the URL, upload a photo of a copyright page, and submit.

## Notes / knobs (env vars, all optional)
- `BOOKSCOUT_SEARCH_PROVIDER` = `openrouter` (default) | `anthropic`
- `BOOKSCOUT_SEARCH_MODEL` — OpenRouter slug for the reasoning model (default
  `anthropic/claude-3.5-sonnet`; `:online` is appended automatically). Adjust if the slug
  isn't available on your account.
- `BOOKSCOUT_ANTHROPIC_SEARCH_MODEL` — model for the native-Claude path.
- `BOOKSCOUT_VALUE_CONFIDENCE_THRESHOLD` — value is withheld below this (default 0.5).
- `BOOKSCOUT_WEB_PORT` / `BOOKSCOUT_WEB_HOST`.

## Not done yet (intentionally)
- Camera capture (upload-only for now), auth, deployment/hosting.
- Storing the image pixels (we store text only); image-feature logging is future work.
- The search-model slug and value calibration will need tuning against your real books.
