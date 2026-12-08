Agent mode. Step 4b: rank fusion and an empty-input fix. Touch only pipeline/fuse.py, tests/test_fuse.py, api/embed.py, tests/test_embed.py and bob_sessions/tasks.json. Be brief: about 12 turns, no exploration.

This task is B13b. Its prompt is already at bob_sessions/prompts/13b-fuse.md. Add B13b to bob_sessions/tasks.json (receipt slug 13b-fuse, plan step "Step 4 (fuse)", prompt 13b-fuse.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; never the literal words "type: summary"; body ends with the trailer "Bob-Task: B13b". No Co-authored-by line. No push. Stage named paths only.

1. pipeline/fuse.py: rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]. Score of an id = sum over the rankings that contain it of 1/(k + rank), rank starting at 1. Return every id once, sorted by score descending; ties keep the order in which ids first appear when reading the rankings in order (ranking 0 top to bottom, then ranking 1, and so on). An id repeated inside one ranking counts only at its first position. Empty input or empty rankings return []. Raise ValueError if k < 1. Tests in tests/test_fuse.py with hand-computed scores, written as fractions (for example 1/61 + 1/62): two rankings with overlap; a tie broken by first appearance; a repeated id inside one ranking; empty input; k=0 raises. Not marked ingest or model. Commit.

2. api/embed.py: Embedder.encode([]) returns a numpy float32 array of shape (0, dim), where dim comes from the model output, without calling np.concatenate on an empty list. Add a test in tests/test_embed.py marked @pytest.mark.model: encode([]) has shape (0, d) where d equals encode(["x"]).shape[1], dtype float32. Commit.

Test rules: never call pytest.skip or importorskip.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
