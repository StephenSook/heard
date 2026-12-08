# Heard -- To-Do List

Each item is sized for one focused chat with an agent.
See plans/PLAN.md for full context on each step.

## Step 1 -- Repo and CI
- [x] Add .gitignore (data/raw/, data/turns/, data/timing/, .env, __pycache__, .next/, node_modules/, *.pdf)
- [x] Add .env.example with OPENROUTER_API_KEY=, OPENROUTER_PROVIDER=, NEXT_PUBLIC_API_URL=
- [x] Create placeholder README.md (project name + one-line description only)
- [x] Add requirements.txt with pinned versions for pdfplumber, rank-bm25, onnxruntime, fastapi, uvicorn, httpx, pytest, mcp
- [x] Create package.json stub in web/ (Next.js App Router)
- [x] Add .github/workflows/ci.yml (Python tests + Node tests)
- [x] Add pre-commit hook script (hooks/pre-commit.sh) with ASCII-only fixture test
- [x] Create .bob/custom_modes.yaml with verbatim-only mode
- [x] Create .bob/rules/ and .bob/rules-verbatim-only/ with initial rule files
- [x] Create empty __init__.py in pipeline/, api/, tests/
- [x] Create data/offsets/.gitkeep, data/timing/.gitkeep, bob_sessions/.gitkeep, evals/labels/.gitkeep
- [x] Add scripts/export_bob_evidence.py stub and docs/BOB-TASKS.md placeholder
- [x] Write tests/test_bob_evidence.py

## Step 2 -- Fetch and Parse
- [ ] Write pipeline/fetch.py (reads data/meetings.csv, downloads PDFs to data/raw/)
- [ ] Write pipeline/parse.py -- standard layout (speaker-turn segmentation, role filter, page+line; no text field in output)
- [ ] Add one-space line number normalisation to parse.py
- [ ] Add word-index detection and exclusion to parse.py
- [ ] Add two-column layout path to parse.py (C14 and C21)
- [ ] Write tests/test_parse.py with fixture PDF
- [ ] Write tests/test_parse_line_number_spacing.py
- [ ] Write tests/test_parse_word_index.py
- [ ] Write tests/test_parse_two_column.py

## Step 3 -- Align and Hook Wire-up
- [ ] Define timing JSON schema in AGENTS.md: [{word, start, end}]
- [ ] Write pipeline/align.py (sliding-window match, records start_second and end_second)
- [ ] Handle unmatched turns: log to data/align_errors.log, exclude from offsets
- [ ] Write tests/test_align.py with fixture timing + turn
- [ ] Update pre-commit hook to check real transcript text (requires step 2 output)

## Step 4 -- Index
- [ ] Download Granite Embedding English R2 int8 ONNX; document in AGENTS.md
- [ ] Write pipeline/index.py (loads offsets, rebuilds text from PDFs, BM25 + dense)
- [ ] Write pipeline/fuse.py (RRF helper)
- [ ] Write tests/test_index.py

## Step 5 -- Answer Engine
- [ ] Write api/schemas.py (Pydantic models for all result types)
- [ ] Write api/safety.py (regex screen for all 5 categories, no network)
- [ ] Write api/granite.py (OpenRouter client, server-side key)
- [ ] Write api/answer.py (five-step pipeline)
- [ ] Write tests/test_safety.py (reads tests/vectors.json, reports per category)
- [ ] Write tests/test_silence.py
- [ ] Write tests/test_answer_contract.py (includes ASCII-only label check)

## Step 6 -- API and Vercel Sizing
- [ ] Measure compressed Vercel function size (model + deps); document in docs/vercel-sizing.md; record fallback
- [ ] Write api/main.py and api/routes.py (three endpoints with CORS)
- [ ] Write api/index.py (Vercel Python function entry point)
- [ ] Write tests/test_api.py
- [ ] Add vercel.json with Python runtime config
- [ ] Remove any Procfile or railway.json

## Step 7 -- Web Core Loop Deployed
- [ ] Scaffold Next.js app in web/ (App Router, TypeScript)
- [ ] Write lib/api.ts and app/page.tsx
- [ ] Write Player.tsx (IFrame Player API getCurrentTime())
- [ ] Write Transcript.tsx (getCurrentTime() polling, not a timer)
- [ ] Write SafetyCard.tsx
- [ ] Write Label.tsx (ASCII-only label, PDF link from meetings.csv)
- [ ] Write component tests (Jest + Testing Library; Label test checks ASCII)
- [ ] Deploy to Vercel project heard-web; verify end-to-end round-trip in production

## Step 8 -- Evals
- [ ] Add gold page+line spans in evals/labels/dev/ for each dev question (two blind labelers; NONE where no clip exists)
- [ ] Write evals/run.py (takes split file arg, --final guard, timestamped output)
- [ ] Write evals/report.py ("Right clip or honest silence: X of N", 95% interval, McNemar test vs BM25 baseline)
- [ ] Write evals/baseline_bm25.py (BM25-only baseline runner)
- [ ] Add eval run to CI as optional job

## Step 9 -- Design Pass
- [ ] Audit all user-facing strings (ASCII only, no AI framing, plain language)
- [ ] Update Label, empty-state ("Nobody at these meetings spoke to this. Try different words.") and loading ("Listening to the meetings...") copy
- [ ] Update SafetyCard.tsx copy (ASCII only)
- [ ] Run axe-core; fix accessibility failures

## Step 10 -- MCP Server
- [ ] Scaffold mcp/server.py with search_meetings and play_clip (official MCP Python SDK)
- [ ] search_meetings returns SafetyCard for emergency/self-harm questions, up to 5 clips otherwise
- [ ] Write tests/test_mcp.py (includes emergency-question -> SafetyCard assertion)
- [ ] Write mcp/README.md

## Step 11 -- Bob Evidence
- [ ] Finalise scripts/export_bob_evidence.py and produce docs/BOB-TASKS.md
- [ ] Write docs/bob-usage.md (under 500 words, ASCII only)
- [ ] Confirm tests/test_bob_evidence.py passes
- [ ] Confirm every Bob commit has a "Bob-Task: <task_id>" trailer
- [ ] Scan all receipts: no key, no token, no transcript passage longer than 25 words
