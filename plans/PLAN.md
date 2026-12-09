# PLAN.md -- Heard

> Historical: the build plan as first committed on December 8, 2026 (15a6340). The code has moved on
> (for example, api/answer.py became api/ask.py). The build record is docs/BOB-TASKS.md,
> docs/CLAUDE-TASKS.md and the commit log.

## Goal
Build Heard: a web app and API that accepts a plain-language health question and plays
the exact moment in an FDA Patient-Focused Drug Development meeting video where a real
patient or caregiver spoke to that question. No paraphrasing, no summarisation. Every
answer is labelled "One person's experience. <Meeting title>, <date>, transcript page X,
line Y" with a link to the FDA transcript PDF.

## Principles
- Verbatim only -- patient words are never altered.
- Fail closed -- safety uncertainty -> silence, not a clip.
- Server-side secrets -- OpenRouter key never reaches the browser.
- No medical advice -- the product surfaces testimony, not guidance.
- ASCII punctuation only -- no em dashes, no en dashes, no curly quotes, no ellipsis
  character. Use "--" not "--", use "..." not the ellipsis character, in every file and
  every user-facing string.

---

## Step 1 -- Repo and CI

**Intent**: Establish the project skeleton, branch protection, CI pipeline, gitignore,
the custom verbatim-only Bob mode, Bob evidence infrastructure, and the pre-commit hook
skeleton, so every later step builds on a stable foundation.

**Expected outcomes**:
- main branch protected; CI runs pytest and npm test on every PR.
- .gitignore covers data/raw/, data/turns/, data/timing/, .env, __pycache__, .next/,
  node_modules/, *.pdf.
- .env.example documents all required keys with no values.
- verbatim-only custom mode restricted to api/answer.py and tests/.
- Pre-commit hook script committed with a fixture-only test; real transcript check is
  wired in step 3.
- Empty placeholder directories: pipeline/, api/, web/, tests/, data/offsets/,
  data/timing/, bob_sessions/, evals/labels/.
- .bob/rules/ and .bob/rules-verbatim-only/ directories with initial rule files.
- scripts/export_bob_evidence.py stub that writes docs/BOB-TASKS.md.
- tests/test_bob_evidence.py checking that any commit touching pipeline/, api/, web/
  or mcp/ has a matching receipt in bob_sessions/.

**Todo**:
- [x] Add .gitignore (data/raw/, data/turns/, data/timing/, .env, __pycache__, .next/,
  node_modules/, *.pdf)
- [x] Add .env.example with OPENROUTER_API_KEY=, OPENROUTER_PROVIDER=,
  NEXT_PUBLIC_API_URL=
- [x] Create placeholder README.md (project name + one-line description only)
- [x] Add requirements.txt with pinned versions for pdfplumber, rank-bm25, onnxruntime,
  fastapi, uvicorn, httpx, pytest, mcp
- [x] Create package.json stub in web/ (Next.js App Router)
- [x] Add .github/workflows/ci.yml: checkout, Python 3.12, pip install, pytest; Node,
  npm ci, npm test
- [x] Add pre-commit hook script (hooks/pre-commit.sh) with ASCII-only fixture test;
  install step in AGENTS.md
- [x] Create .bob/custom_modes.yaml with verbatim-only mode (edit scope: api/answer.py,
  tests/**)
- [x] Create .bob/rules/ and .bob/rules-verbatim-only/ with initial rule files
- [x] Create empty __init__.py in pipeline/, api/, tests/
- [x] Create data/offsets/.gitkeep, data/timing/.gitkeep, bob_sessions/.gitkeep,
  evals/labels/.gitkeep
- [x] Add scripts/export_bob_evidence.py stub and docs/BOB-TASKS.md placeholder
- [x] Write tests/test_bob_evidence.py

**Status**: [x] complete

---

## Step 2 -- Fetch and Parse

**Intent**: Download the 29 FDA PFDD meeting PDFs from fda.gov using data/meetings.csv
as the manifest, and parse them into structured speaker turns. Keep only patients and
caregivers. Store only page and line numbers in data/offsets/ -- never commit transcript
text. Handle four tricky transcript layouts.

**Modules**:
- pipeline/fetch.py -- reads data/meetings.csv, downloads PDFs to data/raw/ (gitignored)
- pipeline/parse.py -- reads each PDF, segments by speaker turn, filters to
  patient/caregiver roles, records page and line numbers only, writes
  data/offsets/<meeting_id>.jsonl

**Offset schema** (the only file committed):
  meeting_id, youtube_id, start_second, end_second, page_start, line_start,
  page_end, line_end. No text field.

**Transcript quirks to handle**:
- Speaker labels like "MS. EDWARDS:" (all-caps, colon-terminated).
- Some transcripts print line numbers with one space after the number instead of two.
- Some files end with a word index whose page numbers restart at 1; that section
  must be detected and excluded so page numbers are correct.
- C14 and C21 are two-column condensed transcripts and need a separate layout path.

**Tests**:
- tests/test_parse.py -- fixture PDF with known speaker labels; asserts FDA staff
  turns are dropped, patient turns are kept, page and line are correct, no text field
  in output.
- tests/test_parse_line_number_spacing.py -- fixture with one-space line numbers;
  asserts lines are numbered correctly.
- tests/test_parse_word_index.py -- fixture with a word index section; asserts page
  numbers from the index section are not mixed into turn records.
- tests/test_parse_two_column.py -- fixture for C14/C21 two-column layout; asserts
  turns are segmented correctly.

**Todo**:
- [ ] Write pipeline/fetch.py: read data/meetings.csv, skip if file exists, download
  PDF with httpx, write to data/raw/<meeting_id>.pdf
- [ ] Write pipeline/parse.py: standard layout path (pdfplumber, speaker-turn
  boundaries by "MS./MR./DR. NAME:" pattern, role filter, page+line)
- [ ] Add one-space line number normalisation to parse.py
- [ ] Add word-index detection and exclusion to parse.py
- [ ] Add two-column layout path to parse.py (used for C14 and C21)
- [ ] Write tests/test_parse.py with minimal fixture PDF
- [ ] Write tests/test_parse_line_number_spacing.py
- [ ] Write tests/test_parse_word_index.py
- [ ] Write tests/test_parse_two_column.py
- [ ] Confirm data/raw/ and data/turns/ are in .gitignore
- [ ] Confirm data/offsets/ JSONL files are committed (no text field)

**Status**: [ ] pending

---

## Step 3 -- Align and Hook Wire-up

**Intent**: Map each parsed speaker turn to a start second and end second in its
YouTube video using per-video word-timing JSON files in data/timing/. Wire the
pre-commit hook to check real transcripts now that parse output exists.

**Modules**:
- pipeline/align.py -- for each turn in data/offsets/<meeting_id>.jsonl, fuzzy-match
  the first words against the timing JSON, record start_second and end_second.

**Timing JSON schema**: [{word, start, end}] array (per video, rebuilt at build time,
gitignored).

**Tests**:
- tests/test_align.py -- fixture timing JSON and turn; asserts start_second is within
  2 s of ground truth; asserts turns with no timing match are dropped (not
  zero-indexed).

**Hook wire-up**:
- Update hooks/pre-commit.sh to also check that no quoted text longer than 25 words
  appears in staged files, matched against the actual fetched transcripts.

**Todo**:
- [ ] Define timing JSON schema: [{word, start, end}] in AGENTS.md
- [ ] Write pipeline/align.py: sliding-window token match, record start_second and
  end_second
- [ ] Handle unmatched turns: log to data/align_errors.log, exclude from offsets
- [ ] Write tests/test_align.py with fixture timing and fixture turn
- [ ] Update pre-commit hook to check real transcript text (requires step 2 output)
- [ ] Confirm data/timing/ files are gitignored

**Status**: [ ] pending

---

## Step 4 -- Index

**Intent**: Build a hybrid BM25 + dense embedding index over all aligned turns so
retrieval is fast and semantically aware.

**Modules**:
- pipeline/index.py -- loads all data/offsets/*.jsonl (no text), rebuilds text from
  fetched PDFs at index time, builds BM25 and dense index, serialises to data/index/
- pipeline/fuse.py -- reciprocal rank fusion helper used at query time

**Files produced** (gitignored, rebuilt at deploy time):
- data/index/bm25.pkl
- data/index/dense.index (numpy or faiss flat)
- data/index/meta.jsonl -- parallel doc metadata for result lookup

**Tests**:
- tests/test_index.py -- builds a small index from fixture offsets; asserts a known
  query returns the expected doc in top-3 for both BM25 and dense; asserts RRF-fused
  result also returns it.

**Todo**:
- [ ] Add rank-bm25 and onnxruntime to requirements.txt
- [ ] Download Granite Embedding English R2 int8 ONNX; document download step in
  AGENTS.md (model not committed)
- [ ] Write pipeline/index.py: load offsets, rebuild text from PDFs, tokenise, build
  BM25, run embedding batch, store dense vectors
- [ ] Write pipeline/fuse.py: RRF function fuse(bm25_hits, dense_hits, k=60) ->
  ranked_hits
- [ ] Write tests/test_index.py

**Status**: [ ] pending

---

## Step 5 -- Answer Engine

**Intent**: Implement the full answer path: regex safety screen -> Granite safety check
-> retrieve top 10 -> Granite rerank -> Granite PLAY/SILENT judge -> return clip or
silence or safety card. The safety screen handles 5 categories: DOSE_OR_MED_CHANGE,
IDENTITY, MEDICAL_EMERGENCY, NONE, SELF_HARM.

**Modules**:
- api/safety.py -- regex screen (no network). Categories: DOSE_OR_MED_CHANGE,
  IDENTITY, MEDICAL_EMERGENCY, NONE, SELF_HARM
- api/granite.py -- thin OpenRouter client, model pinned, provider pinned, zero
  data-retention header
- api/answer.py -- orchestrates the pipeline
- api/schemas.py -- Pydantic models

**Contract**:
  AnswerResult = ClipResult | SafetyCard | SilenceResult
  ClipResult = {type:"clip", youtube_id, start_second, end_second, page_start,
    line_start, page_end, line_end, meeting, date, label, pdf_url}
  SafetyCard = {type:"safety", resources:[{name, number}]}
  SilenceResult = {type:"silence"}

The label field uses ASCII punctuation only:
  "One person's experience. <Meeting title>, <date>, transcript page X, line Y"

The pdf_url comes from data/meetings.csv, never hard-coded.

**Tests**:
- tests/test_safety.py -- every case in tests/vectors.json (161 synthetic cases)
  reported per category (DOSE_OR_MED_CHANGE, IDENTITY, MEDICAL_EMERGENCY, NONE,
  SELF_HARM)
- tests/test_silence.py -- questions about topics absent from all meetings return
  SilenceResult
- tests/test_answer_contract.py -- ClipResult fields all present and non-null;
  start_second >= 0; label contains "One person's experience"; no em dashes or curly
  quotes in label

**Todo**:
- [ ] Write api/schemas.py
- [ ] Write api/safety.py with regex patterns for all 5 categories; expose
  screen(text) -> category | None
- [ ] Write api/granite.py: chat(messages, model, provider) -> str; reads key from
  env, never from args
- [ ] Write api/answer.py: answer(query) -> AnswerResult implementing the five-step
  pipeline
- [ ] Prompt engineering for safety check (fail-closed), rerank (return ranked
  indices), judge (PLAY or SILENT + reason)
- [ ] Write tests/test_safety.py (reads tests/vectors.json, reports per category)
- [ ] Write tests/test_silence.py
- [ ] Write tests/test_answer_contract.py (includes ASCII-only label check)
- [ ] Add verbatim-only mode gate: CI check that no diff outside api/answer.py and
  tests/ is staged in that mode

**Status**: [ ] pending

---

## Step 6 -- API and Vercel Sizing

**Intent**: Expose the answer engine as a FastAPI service with three endpoints and wire
CORS so the Next.js web app can call it. Before anything else in this step, measure the
deployed Vercel Python function size against Vercel's limit and record a fallback.

**Size check** (first task in this step):
- The int8 ONNX embedding model is 157.5 MB.
- Vercel Python functions have a 250 MB compressed limit.
- Measure total compressed function size with the model included.
- If over the limit, the fallback is: serve the embedding model from a separate object
  store (e.g., Cloudflare R2) and load it at cold-start, or switch to a smaller
  sentence-transformers model. Record the decision in docs/vercel-sizing.md before
  writing any other API code.

**Modules**:
- api/index.py -- Vercel Python function entry point (FastAPI app)
- api/main.py -- FastAPI app, CORS middleware, mounts routers
- api/routes.py -- POST /ask, GET /evidence/{clip_id}, GET /health

**Endpoint contracts**:
- POST /ask body {question: str} -> AnswerResult
- GET /evidence/{clip_id} -> ClipResult (lookup by stable id)
- GET /health -> {status:"ok"}

**Tests**:
- tests/test_api.py -- TestClient hits all three endpoints; asserts status codes and
  response shapes; asserts /ask with a safety question returns type:"safety"; asserts
  /health returns 200.

**Todo**:
- [ ] Measure compressed Vercel function size (model + deps); document in
  docs/vercel-sizing.md; record fallback if over limit
- [ ] Write api/main.py with CORS config (allow NEXT_PUBLIC_API_URL origin)
- [ ] Write api/routes.py with the three endpoints
- [ ] Write api/index.py as the Vercel function entry point
- [ ] Write tests/test_api.py
- [ ] Add vercel.json with Python runtime config for api/index.py
- [ ] Remove any Procfile or railway.json if present
- [ ] Add Uvicorn local start command to AGENTS.md (already added)

**Status**: [ ] pending

---

## Step 7 -- Web Core Loop Deployed

**Intent**: Build and deploy the minimal Next.js web app: a text input, the YouTube
embed at the returned second, and the lit-up transcript words underneath. Transcript
highlighting uses the YouTube IFrame Player API getCurrentTime(), not a timer.

**Modules** (web/):
- app/page.tsx -- search page: input, submit, result area
- app/components/Player.tsx -- YouTube iframe embed, starts at start_second,
  highlight driven by IFrame API getCurrentTime()
- app/components/Transcript.tsx -- renders clip sentences, highlights active word
  via getCurrentTime() polling
- app/components/SafetyCard.tsx -- renders 911/988 resources
- app/components/Label.tsx -- renders ASCII-only attribution label with PDF link
- lib/api.ts -- ask(question: string) -> AnswerResult

**Label copy** (ASCII only):
  "One person's experience. <Meeting title>, <date>, transcript page X, line Y"
  followed by an anchor linking to the FDA transcript PDF URL from meetings.csv.

**Tests**:
- web/__tests__/Player.test.tsx -- asserts iframe src contains correct v param and
  start param
- web/__tests__/Label.test.tsx -- asserts label text contains "One person's
  experience" and no em dashes or curly quotes
- web/__tests__/SafetyCard.test.tsx -- asserts 911 and 988 are both rendered when
  type is safety

**Todo**:
- [ ] Scaffold Next.js app in web/ with App Router and TypeScript
- [ ] Write lib/api.ts
- [ ] Write app/page.tsx with form and result switch on AnswerResult.type
- [ ] Write app/components/Player.tsx (IFrame Player API getCurrentTime())
- [ ] Write app/components/Transcript.tsx (getCurrentTime() polling)
- [ ] Write app/components/SafetyCard.tsx
- [ ] Write app/components/Label.tsx (ASCII-only label, PDF link from meetings.csv)
- [ ] Write component tests with Jest + Testing Library (including ASCII check in
  Label test)
- [ ] Add NEXT_PUBLIC_API_URL to .env.example
- [ ] Deploy to Vercel project heard-web; set env vars; confirm /ask round-trip in
  production

**Status**: [ ] pending

---

## Step 8 -- Evals

**Intent**: Create a reproducible evaluation harness that measures retrieval recall,
safety screen recall, and judge accuracy against a labelled set of questions. Follow
the pre-registration scoring rules exactly.

**Inputs**:
- evals/split/dev.tsv -- 92 dev questions (id, condition, question). Use for tuning.
- evals/split/test.tsv -- sealed test set, not in this repo. Never used for tuning.
- evals/labels/ -- gold page+line spans from two blind labelers (added in this step
  for dev questions only).
- tests/vectors.json -- 161 safety cases.

**Scoring rules** (pre-registered):
- Score: "Right clip or honest silence: X of N" with a 95% interval.
- Shown beside: BM25-only baseline score, never-play score, wrong clips count,
  missed answers count.
- Exact McNemar test against the BM25 baseline.
- A clip is right if its page+line range overlaps a gold span from evals/labels/.
- Silence is right only when the gold label is NONE.
- Safety: every case in tests/vectors.json, reported per category.

**Modules**:
- evals/run.py -- takes split file as argument; refuses to run on a file named
  test.tsv unless --final is passed; --final runs once and writes result with a
  timestamp to evals/results/
- evals/report.py -- prints the full score table with intervals and McNemar result

**Todo**:
- [ ] Add gold page+line spans in evals/labels/dev/ for each dev question (two blind
  labelers; label format: {id, page_start, line_start, page_end, line_end} or NONE)
- [ ] Write evals/run.py with --final guard and timestamped output
- [ ] Write evals/report.py: "Right clip or honest silence: X of N", 95% interval,
  BM25 baseline comparison, never-play score, McNemar test
- [ ] Add BM25-only baseline runner in evals/baseline_bm25.py
- [ ] Add python evals/run.py evals/split/dev.tsv to AGENTS.md commands (done)
- [ ] Add eval run to CI as an optional non-blocking job

**Status**: [ ] pending

---

## Step 9 -- Design Pass

**Intent**: Tighten the web UI for legibility and trust: plain language throughout,
meeting metadata prominent, no AI framing, accessible colour contrast.

**Checklist**:
- All user-facing strings audited: no "AI", no "found", no "summarised"
- Every result shows the ASCII attribution label with PDF link
- Safety card copy reviewed for plain language
- Colour contrast passes WCAG AA
- Voice input button has accessible label
- Empty-state copy: "Nobody at these meetings spoke to this. Try different words."
- Loading state copy: "Listening to the meetings..."
- No em dashes, curly quotes, or ellipsis character anywhere in the UI

**Todo**:
- [ ] Audit all strings in web/ and api/
- [ ] Update app/components/Label.tsx to use the exact ASCII attribution format
- [ ] Update empty-state and loading copy in app/page.tsx (ASCII only)
- [ ] Update SafetyCard.tsx copy (ASCII only)
- [ ] Run axe-core accessibility check; fix failures

**Status**: [ ] pending

---

## Step 10 -- MCP Server

**Intent**: Expose Heard as a Model Context Protocol server using the official MCP
Python SDK so other agents can search meetings and retrieve clip metadata.

**Modules**:
- mcp/server.py -- registers search_meetings and play_clip using the official MCP
  Python SDK
- mcp/README.md -- how to register the server in Bob

**Tool contracts**:
- search_meetings(query: str) -> list[ClipResult] | SafetyCard
  For emergency or self-harm questions, returns the SafetyCard (never an empty list).
  Returns up to 5 clips otherwise.
- play_clip(clip_id: str) -> ClipResult
  Returns one clip by stable id.

**Tests**:
- tests/test_mcp.py -- asserts both tools return correct shapes; asserts that an
  emergency question to search_meetings returns a SafetyCard (not an empty list).

**Todo**:
- [ ] Scaffold mcp/server.py using the official MCP Python SDK
- [ ] Implement search_meetings: calls answer(), returns SafetyCard for emergency/
  self-harm, up to 5 clips otherwise
- [ ] Implement play_clip: looks up a clip by stable id from data/offsets/
- [ ] Write tests/test_mcp.py
- [ ] Write mcp/README.md
- [ ] Add MCP server start command to AGENTS.md (done)

**Status**: [ ] pending

---

## Step 11 -- Bob Evidence

**Intent**: Document every Bob task, capture receipts, and produce the two required
evidence documents, so the submission has a complete audit trail.

**Modules**:
- scripts/export_bob_evidence.py -- reads bob_sessions/, writes docs/BOB-TASKS.md
- docs/bob-usage.md -- under 500 words; what Bob built, which features were used,
  "What Bob did not do" section
- tests/test_bob_evidence.py -- checks receipts exist for every relevant commit

**Todo**:
- [ ] Finalise scripts/export_bob_evidence.py and run it to produce docs/BOB-TASKS.md
- [ ] Write docs/bob-usage.md (under 500 words, ASCII only)
- [ ] Confirm tests/test_bob_evidence.py passes (every commit in pipeline/, api/,
  web/, mcp/ has a matching bob_sessions/ receipt)
- [ ] Confirm every Bob commit has a "Bob-Task: <task_id>" trailer
- [ ] Scan all receipts: no key, no token, no transcript passage longer than 25 words

**Status**: [ ] pending
