# Heard

Ask a health question. Hear the moment a real patient answered it, in their own
voice, at an FDA public meeting. If no one did, Heard says so and plays nothing.

Live: https://heard-voices.vercel.app

## What it does

- You ask a question, for example how a hospital treated someone with sickle cell
  disease.
- Heard finds the turn in an FDA Patient-Focused Drug Development meeting where a
  patient or caregiver spoke to it, and returns FDA's video at that second with the
  transcript page and line.
- It plays the original recording and never writes or summarizes for a patient; the on-screen
  transcript masks some names.
- If it finds no clear match at these meetings, it stays silent.
- If the question sounds like an emergency or self-harm, it shows 911 or 988 and
  plays nothing.
- You can type the question or tap Ask out loud (desktop browsers with WebGPU): IBM
  Granite Speech turns your voice into words on your own computer, and you check
  them before you ask.
- Share a clip as a link (`/m/<clip id>`), or print it for an appointment with
  room for your own notes.

## Where to use it

- Web: https://heard-voices.vercel.app
- Android: the APK on the [Releases page](https://github.com/StephenSook/heard/releases)
  (signing certificate SHA-256 in the release notes).
- iPhone: `ios/` (SwiftUI); submitted to the App Store and waiting for review.
- Any MCP client: `https://heard-voices.vercel.app/api/mcp` with the tools
  `list_meetings` and `ask_heard` (`heard_mcp/`).

## How it works

1. Read the text lines of FDA's transcript PDFs with Docling, cross-checked with
   pdftotext.
2. Estimate word times against public copies of FDA's meeting videos with whisper.cpp.
   Only meetings that pass every check are indexed (`data/gates.json`).
3. Search with BM25 and Granite Embedding English R2 (int8 ONNX), fused with
   reciprocal rank fusion.
4. IBM Granite 4.2 8B, open weights, served by OpenRouter on CoreWeave, screens the
   question for safety, reranks the passages, and decides to play or stay silent.
   A regex screen runs first with no network. If any check fails, Heard fails
   closed: no clip.

The safety screen is tested against 180 synthetic cases in `tests/vectors.json`.

## Check the numbers yourself

Every published number is re-scored from files in this repo, with no key and no
model:

```
pip install -r requirements.txt
python -m evals.verify data/evidence/test.json data/evidence/test-labels.tsv data/evidence/test-questions.tsv data/evidence/test-gates.json
python -m evals.verify data/evidence/dev.json data/evidence/dev-labels.tsv data/evidence/dev-questions.tsv data/evidence/dev-gates.json
```

Each prints MATCH or MISMATCH. The running app does the same check at
`GET /api/evidence`. The test questions were sealed by hash and run once, on
December 8; the hash, the scoring rule, and what the check can and cannot prove are
in `evals/README.md`.

## Run it

The fastest way to try Heard is the live site above; no account or key is needed.

To run the tests and the checks above on your own machine:

```
pip install -r requirements.txt
pytest -m "not ingest and not model and not ios_build"
```

To run the API yourself you also need the search index, which this repo does not
ship: it holds transcript text, and court-reporter transcript text is kept out of
git. Build it from FDA's public transcript PDFs and word timing, then start the API:

```
python -m pipeline.fetch                                  # FDA transcript PDFs into data/raw/
python -m pipeline.build_offsets --timing-dir PATH        # needs whisper.cpp word-timing files
python -m pipeline.get_model                              # embedding model, sha256 checked
python -m pipeline.index                                  # data/index/
uvicorn main:app --port 8000                              # needs OPENROUTER_API_KEY (see .env.example)
```

`AGENTS.md` lists every command.

## Built with IBM Bob

Most of the product code was written by IBM Bob in headless sessions.

- `bob_sessions/`: every session receipt and prompt.
- `docs/BOB-TASKS.md`: one row per Bob task, with cost, turns and commits.
- `docs/BOB-LEDGER.md`: Bob's share of product lines, from `git blame`.
- `docs/CLAUDE-TASKS.md`: the few tasks Claude built while Bob was unavailable (the
  service rejected our key on December 8, and later a plan ran out of Bobcoins).
  Those commits say so in their message.

## Data

This repo holds no transcript text and no speaker names: only page and line
numbers, word times and hashes. A test checks every committed offset record for
exactly those fields, and a pre-commit hook blocks any run of more than 25 words
that appears in a transcript. When a speaker introduces themselves by name, the clip
starts after the name, and clips where a speaker says their own name or names a family member are removed
(`data/removed_clips.txt`). Anyone can ask to remove a clip from the clip's own
"Ask to remove this clip" link.

## Not affiliated with FDA

Heard is not affiliated with or endorsed by FDA. It links to FDA's public meeting
videos and transcripts and uses no FDA logo.

## License

Apache-2.0. See `LICENSE`.
