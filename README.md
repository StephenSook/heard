# Heard

Ask a health question. Hear the moment someone answered it, in their own voice,
at an FDA patient meeting. If Heard finds no clear match, it says so and plays
nothing.

Live: https://heard-voices.vercel.app

Watch the demo: https://youtu.be/wbGceMnHCcc

## What it does

- You ask a question, for example how a hospital treated someone with sickle cell
  disease.
- Heard searches FDA Patient-Focused Drug Development meetings for a passage that
  answers it, and starts the video near the matching passage, with the transcript
  page and line. Most clips are patients and caregivers; Heard removes
  professional and interpreted speech, and a few professional remarks may remain.
- It plays the original recording and does not generate patient testimony; the
  on-screen transcript masks some names.
- If it finds no clear match, it says so and plays nothing.
- When Heard flags a crisis, it shows a safety card (911, and 988 for a mental
  health crisis) before playback. Early text rules run before any server model
  call.
- You can type the question or tap Ask out loud (desktop browsers with WebGPU): IBM
  Granite Speech turns your voice into words on your own computer, and you check
  them before you ask.
- Share a clip as a link (`/m/<clip id>`), or print it from the web for an
  appointment, with room for your own notes.

## Where to use it

- Web: https://heard-voices.vercel.app
- Android: the APK on the [Releases page](https://github.com/StephenSook/heard/releases)
  (signing certificate SHA-256 in the release notes).
- iPhone: `ios/` (SwiftUI); submitted for App Store review on December 9.
- MCP clients that support remote HTTP: `https://heard-voices.vercel.app/api/mcp` with the tools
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
   A regex screen runs first with no network. If Heard cannot verify the final
   playback decision, no clip plays.

The offline safety rules are tested against 180 synthetic cases in `tests/vectors.json`.

## Check the numbers yourself

On 107 held-out questions, scored once on December 8, Heard matched the labels
41 times and keyword search 17. Heard played a wrong clip 31 times, keyword
search 85. Heard has not been tested with patients yet.

The three published search evaluations can be re-scored from saved responses,
with no key and no model:

```
pip install -r requirements.txt
python -m evals.verify data/evidence/test.json data/evidence/test-labels.tsv data/evidence/test-questions.tsv data/evidence/test-gates.json
python -m evals.verify data/evidence/dev.json data/evidence/dev-labels.tsv data/evidence/dev-questions.tsv data/evidence/dev-gates.json
python -m evals.verify data/evidence/test-addendum.json data/evidence/test-labels.tsv data/evidence/test-questions.tsv data/evidence/test-addendum-gates.json
```

Each prints MATCH or MISMATCH. The running app does the same check at
`GET /api/evidence`. The question file is pinned by hash. 107 held-out questions
were scored on December 8, and 20 previously unscored questions (the four meetings
added that night) on December 9; the hash, the scoring rule, the deviations, and
what the check can and cannot prove are in `evals/README.md`.

## Run it

The fastest way to try Heard is the live site above; no account or key is needed.

To run the tests and the checks above on your own machine (Python 3.12; use a full
clone, because two tests read the git history):

```
pip install -r requirements.txt
pytest -m "not ingest and not model and not ios_build"
```

To run the API yourself you also need the search index, which this repo does not
ship: it holds transcript text, and court-reporter transcript text is kept out of
git. You need `pdftotext`, the ingest dependencies (`requirements-ingest.txt`) and
whisper.cpp word-timing files built outside the repo (`data/timing/` holds only a
placeholder). Then:

```
pip install -r requirements-ingest.txt
python -m pipeline.fetch                                  # FDA transcript PDFs into data/raw/
python -m pipeline.build_offsets --timing-dir PATH        # needs whisper.cpp word-timing files; stops without them
python -m pipeline.get_model                              # embedding model, sha256 checked
python -m pipeline.index                                  # data/index/
python scripts/prune_index.py data/index data/removed_clips.txt
uvicorn main:app --port 8000                              # needs OPENROUTER_API_KEY (see .env.example)
```

A browser smoke test walks the judge path on the live site (it needs Chrome and spends
a few cents of model credit):

```
pip install -r e2e/requirements.txt
pytest e2e
```

`AGENTS.md` lists the main build commands.

## Built with IBM Bob

Most of the product code was written by IBM Bob in headless sessions.

- `bob_sessions/`: 155 receipt files for 135 headless tasks, and the prompts
  (some key checks saved no receipt).
- `docs/BOB-TASKS.md`: one row per receipt file, with costs, turns and commits
  where recorded.
- `docs/BOB-LEDGER.md`: nonblank lines in selected product files, credited by the
  last modifying commit's Bob-Task trailer.
- `docs/CLAUDE-TASKS.md`: the changes Claude made while Bob was unavailable (the
  service rejected our key on December 8, and Bob budgets ran out on December 8
  and 9). Those commits say so in their message.

## Data

Committed offset records omit transcript words and speaker names. They store IDs,
roles, transcript coordinates, timing and alignment fields, and a test checks
their schema. With the source PDFs and local environment installed, a pre-commit
hook checks staged text for runs of 26 or more transcript words. Heard trims
detected name introductions and removes clips confirmed to identify a speaker or
family member (`data/removed_clips.txt`). Speakers, family and caregivers can
request a removal through GitHub, from the clip's "Ask to remove this clip" link.

## Not affiliated with FDA

Heard is not affiliated with or endorsed by FDA. It links to FDA's public meeting
videos and transcripts and uses no FDA logo.

## License

Apache-2.0. See `LICENSE`.
