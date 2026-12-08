Plan mode. Do not write product code yet. Write three things: AGENTS.md, plans/PLAN.md, and a to-do list.

What we are building: Heard, for the IBM AI Builders Challenge (AI for Good). A person types or says a health question in plain words. Heard plays the exact moment in an FDA patient meeting video where a real patient or caregiver spoke to that question, in FDA's own YouTube player at that second, with the transcript words lit up underneath as they are spoken. If nobody at the meetings said it, Heard says so and plays nothing. If the question sounds like a medical emergency or self-harm, Heard shows what to do first (911, 988) and plays nothing. Heard never writes, summarizes or changes a patient's words.

Data:
- 29 FDA Patient-Focused Drug Development meetings: public transcript PDFs on fda.gov (each has printed page and line numbers) and the matching FDA YouTube videos.
- A word-timing JSON per video (words with start seconds) will be placed in data/timing/.
- Transcript text and media are never committed. A fetch script downloads the PDFs into data/ (gitignored). We ship only derived offsets: video id, start second, page, line.

Pipeline (Python 3.12):
1. Parse each PDF into speaker turns with page and line. Keep only patients and caregivers; drop FDA staff, moderators and clinicians presenting. Strip speaker names.
2. Align each turn to video seconds using the timing files.
3. Index: BM25 plus IBM Granite Embedding English R2 (int8 ONNX), fused with reciprocal rank fusion.
4. Answer: regex safety screen with no network first, then a Granite 4.2 8B safety check that fails closed, then retrieve the top 10, Granite 4.2 8B rerank, then a Granite 4.2 8B PLAY or SILENT judge, then return the clip (video id, start second, page, line, words) or silence or the safety card. Granite runs through OpenRouter, pinned to one provider with zero data retention. The key stays server-side, never in a browser bundle.

Surfaces: an API (/ask, /evidence, /health) and a web app (Next.js) on Vercel. Later: an MCP server with search_meetings and play_clip.

Rules for this repo:
- A "verbatim-only" custom mode that may edit only the answer path and its tests.
- A hook that blocks any quoted patient text not found in the transcript.
- Tests: the safety vectors in tests/vectors.json (I will add the file), silence questions, and answer-path contract tests.
- Atomic commits, one logical change each. No secrets in git (.env.example only). No AI co-author trailers in commits.
- Plain words in every user-facing string. Never "AI found the answer". Every answer is labelled "One person's experience" with the meeting, date, page and line.

Deliver:
1. AGENTS.md, under 60 lines, a neutral build guide (stack, commands, conventions).
2. plans/PLAN.md: modules, files and tests for each step, in this order: repo and CI, fetch and parse, align, index, answer engine, API, web core loop deployed, evals, design pass, MCP server.
3. A to-do list. Keep each step small enough for one new chat.
