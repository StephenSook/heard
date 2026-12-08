Agent mode. Step 3: word timing and alignment. Touch only the files named here. Keep it to about 30 turns.

This task is B11. Its prompt is already at bob_sessions/prompts/11-step3-align.md. Add B11 to bob_sessions/tasks.json (receipt slug 11-step3-align, plan step "Step 3 (align)", prompt 11-step3-align.md). Never create, edit or delete files in bob_sessions/receipts/.

One commit per item. Write a real subject in the form "<type>: <what changed>" (for example "feat: add pipeline/segment.py"); never the literal words "type: summary"; body ends with the trailer "Bob-Task: B11". No Co-authored-by line. No push. Stage named paths only. Standard library only (difflib, bisect, json); no new dependencies.

Inputs you do not see in git: per-video word-timing files made by whisper.cpp with one word per segment. Shape: {"transcription": [{"offsets": {"from": <ms>, "to": <ms>}, "text": " word"}, ...]}; the first segment can have empty text. A meeting can have several videos (video_ids in data/meetings.csv, space separated, in order).

1. pipeline/timing.py
   - Frozen dataclass Word(video_id: str, word: str, start: float, end: float) (seconds within its own video).
   - whisper_words(path: Path, video_id: str) -> list[Word]: skip segments whose text is empty after strip.
   - meeting_words(video_ids: list[str], timing_dir: Path) -> list[Word]: concatenate the videos' words in manifest order; raise FileNotFoundError naming the missing video id.
   - normalize(token: str) -> str: lower case, drop every character that is not a letter or digit; tokens that become empty are dropped by tokens(text) -> list[str].
   Commit.

2. pipeline/align.py (the measured method; keep these values)
   - align(t_tokens: list[str], w_tokens: list[str]) -> list[int | None]: for each transcript token, the index of its matched word or None. Anchors are 6-grams that occur exactly once in t_tokens and exactly once in w_tokens; keep the longest chain of anchors increasing in both sequences; inside each gap between consecutive chain anchors (and before the first and after the last), when both gap lengths are under 4,000 tokens, use difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() to match equal tokens. The result must be strictly increasing wherever not None.
   - coverage(mapping) -> float: share of tokens matched.
   - backward_jumps(mapping, words, limit_s=1.0) -> int: consecutive matched tokens within the same video whose start time goes back more than limit_s.
   - word_times(span: range, mapping, words) -> list[float | None]: start time of each token's matched word, rounded to 0.01.
   - clip_bounds(span: range, next_span: range | None, mapping, words) -> dict | None with keys video_id, start_s, end_s, interpolated. Start: the first matched token among the span's first 5 tokens gives t; if none, interpolate linearly by token position between the nearest matched tokens before and after the span start, only when both are in the same video, and set interpolated True; if neither works return None (the turn is dropped, never placed at second 0). start_s = max(0, t - 0.7). The clip's video is the start word's video. end_s = the next span's first matched word time when it is in the same video, else the last matched word of this span in this video plus 0.5. A clip never spans two videos.
   - long_turn_start_found(span, mapping) -> bool: for spans of 50 tokens or more, True when any of the first 5 tokens is matched.
   Commit.

3. tests/test_align.py with synthetic words and text (never real transcript text): exact alignment of identical sequences; a deleted and an inserted word inside a gap still align around them; a repeated phrase does not become an anchor; a two-video meeting yields clips that each stay in one video; an unmatched turn start is interpolated and flagged; a span with no matched token returns None; backward_jumps counts a planted jump; start_s never goes below 0; whisper_words skips the empty first segment and meeting_words raises for a missing video. Commit.

4. tests/test_commit_hygiene.py: read git log over the whole history (CI checks out with fetch-depth 0); fail if any commit message contains "co-authored-by" (case-insensitive), if any subject equals "type: summary", or if any subject is longer than 100 characters. Name the offending short SHA in the failure. Commit.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B11 receipt; do not work around it. Reply with the commit list and the test count.
