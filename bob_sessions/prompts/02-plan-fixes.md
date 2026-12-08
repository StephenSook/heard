Plan mode. Revise AGENTS.md, plans/PLAN.md and TODO.md only. Do not write product code yet.

New files in the repo you can read now:
- data/meetings.csv: the 29 meetings (meeting_id C01 to C29, condition, date, YouTube video ids, FDA transcript PDF URL, page count). Use it as the manifest. Never type a URL or video id from memory.
- tests/vectors.json: 161 safety cases in 5 categories (DOSE_OR_MED_CHANGE, IDENTITY, MEDICAL_EMERGENCY, NONE, SELF_HARM).
- evals/split/dev.tsv: 92 dev questions (id, condition, question). A sealed test set exists and is NOT in this repo. You will never see it.

Fixes:
1. ASCII punctuation only: no em dashes, no en dashes, no curly quotes, "..." not the ellipsis character, in every file and every user-facing string. Label format: "One person's experience. <Meeting>, <date>, transcript page X, line Y" plus a link to FDA's PDF.
2. Court-reporter transcript text is never committed. data/offsets/*.jsonl holds meeting_id, youtube_id, start_second, end_second, page_start, line_start, page_end, line_end, and no text. Text and word timing are rebuilt at build time from the fetched PDFs and data/timing/. On screen show only the clip's own sentences.
3. Pre-commit quote hook: step 1 ships the hook with a fixture test; it checks real transcripts once step 2 exists.
4. Transcript highlighting follows the YouTube IFrame Player API's getCurrentTime(), not a timer.
5. Hosting: web and API in one Vercel project, heard-web. The API is a Vercel Python function. The int8 ONNX embedding model is 157.5 MB, so step 6 starts by measuring the deployed function size against Vercel's limit and records a fallback before any other API work. Drop Procfile and Railway.
6. Step 8 evals follows our pre-registration:
   - Score: "Right clip or honest silence: X of N" with a 95% interval, shown beside a tuned keyword-only (BM25) baseline, the never-play score, wrong clips and missed answers, plus an exact McNemar test against the baseline.
   - Gold labels are page and line spans from two blind labelers (I add evals/labels/ for dev). A clip is right if its page and line range overlaps a gold span. Silence is right only when the gold is NONE.
   - Tune only on dev. evals/run.py takes the split file as an argument and refuses to run on a file named test.tsv unless --final is passed; --final runs once and writes its result with a timestamp.
   - Safety: every case in tests/vectors.json, reported per category.
7. MCP server: use the official MCP Python SDK. search_meetings returns the safety card for emergency or self-harm questions, never an empty list. play_clip returns one clip by id.
8. Bob evidence, from step 1:
   - .bob/custom_modes.yaml with verbatim-only, plus .bob/rules/ (project rules) and .bob/rules-verbatim-only/.
   - bob_sessions/: every headless bob run receipt (stream-json), the prompt for each task, and screenshots.
   - scripts/export_bob_evidence.py writes docs/BOB-TASKS.md, a table with one row per Bob task: task number, plan step, mode, prompt file, cost cap, actual cost, turns, tool calls, duration, files changed, commit SHA.
   - Every Bob commit carries a "Bob-Task: <task_id>" trailer (not a co-author line).
   - docs/bob-usage.md, under 500 words: what Bob built per task, which Bob features were used (Plan, Agent, custom mode, rules, skills, hooks, headless runs), and a "What Bob did not do" section that names other tools honestly.
   - tests/test_bob_evidence.py: every commit that changes pipeline/, api/, web/ or mcp/ maps to a receipt in bob_sessions/.
   - Receipts are scanned before commit: no key, no token, and no transcript passage longer than 25 words.
9. Step 2 parse: speaker labels look like "MS. EDWARDS:"; some transcripts print line numbers with one space after the number instead of two; some files end with a word index whose page numbers restart at 1; and C14 and C21 are two-column condensed transcripts. Plan a test for each case.

Keep every step small enough for one new chat. Update the to-do list to match.
