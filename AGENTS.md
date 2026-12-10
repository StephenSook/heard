# AGENTS.md -- Heard build guide

## What this repo is
Heard starts an FDA Patient-Focused Drug Development meeting video near the moment
someone, mostly a patient or caregiver, spoke to a health question. It never writes,
summarises or changes patient words.

## Stack
| Layer | Technology |
|---|---|
| Pipeline | Python 3.12, Docling text-line cells (pdftotext cross-check), whisper.cpp word times from public-domain copies (built outside the repo), BM25Okapi, Granite Embedding English R2 (int8 ONNX), reciprocal rank fusion |
| LLM calls | Granite 4.2 8B via OpenRouter -- safety check, rerank, PLAY/SILENT judge |
| API | FastAPI app in api/app.py, entrypoint main.py, deployed as a Vercel Services backend (vercel.json) |
| Web | Next.js (App Router), Vercel project heard-web |
| CI | GitHub Actions |
| MCP | heard_mcp/ on the official MCP Python SDK (tools list_meetings, ask_heard), stdio and hosted at /api/mcp |

## Meeting manifest
29 meetings are listed in data/meetings.csv (columns: meeting_id, condition, date,
video_ids, transcript_pdf_url, transcript_pages). Never type a URL or video id from
memory -- always read the CSV.

## Commands
```
# install Python deps (add requirements-ingest.txt for Docling and the ingest tests)
pip install -r requirements.txt

# fetch transcript PDFs (data/raw/, gitignored)
python -m pipeline.fetch

# build text-free offsets from Docling cells and whisper.cpp timing files
python -m pipeline.build_offsets --timing-dir PATH [--only C26]

# download and verify the embedding model (models/, gitignored)
python -m pipeline.get_model

# build the search index (data/index/, gitignored, ships in the deploy bundle)
python -m pipeline.index

# drop clips on data/removed_clips.txt from the built index (keeps their words out of the bundle)
python scripts/prune_index.py data/index data/removed_clips.txt

# run the API locally (port 8000; the web dev server proxies /api to it)
uvicorn main:app --port 8000

# run web locally
cd web && npm ci && npm run dev

# run the tests CI runs on every push (add -m ingest, model or ios_build for those suites)
pytest -m "not ingest and not model and not ios_build"

# browser smoke tests against the live site (Chrome; spends a few cents of model credit)
pip install -r e2e/requirements.txt && pytest e2e

# dev evals (engine, keyword baseline, never-play)
python -m evals.run

# final evals: once only, on the sealed test split (see evals/README.md)
python -m evals.run --final --questions PATH --labels PATH

# MCP server over stdio
python -m heard_mcp.server
```

## Label format
Every clip result carries exactly this label (ASCII punctuation only):

  "One person's experience. <Meeting title>, <date>, transcript page X, line Y"

followed by a link to the FDA transcript PDF URL read from data/meetings.csv.
No em dashes, no en dashes, no curly quotes, no ellipsis character.

## Conventions
- **Verbatim only**: patient words are never paraphrased, summarised or rewritten.
- **Fail closed**: if the safety screen or the LLM safety check is uncertain, show the
  outage card (911 and 988) and play nothing.
- **ASCII punctuation only**: no em dashes, en dashes, curly quotes or ellipsis
  character (...). This applies to every file and every user-facing string.
- **Secrets**: .env.example only. The OpenRouter key is server-side; it must never
  appear in a browser bundle or git history.
- **Commits**: atomic, one logical change each. No "Co-authored-by" AI trailers.
  Every Bob commit carries a "Bob-Task: <task_id>" trailer.
- **Data -- what is committed**:
    - data/meetings.csv -- the manifest (committed)
    - data/offsets/<meeting_id>.jsonl -- fields: meeting_id, video_id, role,
      label_hash, page_start, line_start, page_end, line_end, start_second,
      end_second, match_share, n_words, word_times, interpolated.
      No text field and no speaker name. (committed for meetings that pass
      every gate; data/gates.json is the gate report)
    - data/timing/.gitkeep -- placeholder only; word-timing JSON files are rebuilt
      at build time, never committed.
  Raw PDFs, word-timing JSON, and transcript text are gitignored.
- **On screen**: show only the sentences that belong to the clip. Never commit,
  log or republish court-reporter transcript text. At run time the text leaves
  the function in two places only: the retrieved passages for one question go to
  the hosted Granite rerank and judge calls (OpenRouter on CoreWeave, zero data
  retention, logging off), and the chosen clip's own words go to the browser.
  Text and word timing are rebuilt at build time from the fetched PDFs and
  data/timing/.
- **Plain language**: no jargon in user-facing strings. Never say "AI found the
  answer". Use "..." not the ellipsis character.
- **Safety first**: regex screen (no network) -> Granite safety check -> retrieve ->
  rerank -> PLAY/SILENT judge. If the question signals emergency or self-harm, show
  911/988 card and play nothing.
  Safety categories: DOSE_OR_MED_CHANGE, IDENTITY, MEDICAL_EMERGENCY, NONE,
  SELF_HARM. See tests/vectors.json (180 synthetic cases).
- **Custom mode**: verbatim-only mode may edit only api/ask.py and tests/ (defined; no Bob run used it).
- **Hook**: the pre-commit hook blocks any double-quoted passage longer than 25 words
  that appears in the source transcript, because transcript text must not enter git;
  it ships with a fixture test, and a second guard checks the real transcripts when
  data/raw/*.pdf is present.
- **Transcript highlighting**: follows the YouTube IFrame Player API getCurrentTime(),
  not a timer.
- **Hosting**: one Vercel project (heard-web) contains both web and API. The API is
  a Vercel Python function. Vercel's Python function limit is 500 MB uncompressed;
  the measured bundle (dependencies, model and index) is about 361 MB.
  Procfile and Railway are not used.

## Embedding model
Granite Embedding English R2 int8 ONNX, about 161 MB unpacked. Not committed:
`python -m pipeline.get_model` downloads it and checks every file's sha256. The size matters for Vercel function limits (see step 6 in PLAN.md).

## Bob evidence
- .bob/custom_modes.yaml: verbatim-only mode
- .bob/rules/: project rules
- .bob/rules-verbatim-only/: mode-scoped rules
- bob_sessions/: every headless Bob run receipt (stream-json), prompt file, and
  screenshots
- scripts/export_bob_evidence.py: writes docs/BOB-TASKS.md (table with one row per
  Bob task: task number, plan step, mode, prompt file, cost cap, actual cost, turns,
  tool calls, duration, files changed, commit SHA)
- docs/bob-usage.md: under 500 words; what Bob built per task, which Bob features
  were used, and a "What Bob did not do" section
- tests/test_bob_evidence.py: every commit that changes pipeline/, api/, web/,
  heard_mcp/ or the iPhone and Android app source maps to a receipt in bob_sessions/, or is a Claude-built task listed in
  docs/CLAUDE-TASKS.md (only while Bob is unavailable; such commits carry
  "Claude-Task: <id>" and "Built-by: Claude (Bob unavailable)")
- docs/BOB-LEDGER.md (scripts/bob_ledger.py): the Bob share of product lines,
  from git blame
- Receipts are scanned before commit: no key, no token, and no transcript passage
  longer than 25 words
