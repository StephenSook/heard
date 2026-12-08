Agent mode. Step 2: margin-column filter in pair_cells. Touch only pipeline/lines.py, tests/test_lines.py and bob_sessions/tasks.json. Be brief: about 14 turns, no exploration.

This task is B09e. Its prompt is already at bob_sessions/prompts/09e-margin-column.md. Add B09e to bob_sessions/tasks.json (receipt slug 09e-margin-column, plan step "Step 2 (margin column)", prompt 09e-margin-column.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; never the literal words "type: summary"; body ends with the trailer "Bob-Task: B09e". No Co-authored-by line. No push. Stage named paths only.

Problem (measured on the real Docling cells): body text that starts with a number (for example "24 months and its fatal..." or "12 patients said") sits left of the 0.3 x page-width cutoff, so pair_cells reads it as a margin line number. That makes duplicate (page, line) keys or impossible lines. Real margin numbers are right-aligned: on one page two-digit numbers share one x (for example 65.4) and one-digit numbers share another (for example 73.2).

1. In pipeline/lines.py pair_cells, per page, after finding the candidate number cells (cases a and b, as today):
   - For each digit count (1 and 2), the column is the most common x among that page's candidates with that digit count, with x rounded to 0.1.
   - A candidate is on-column when abs(x - column for its digit count) <= 3.
   - Keep every on-column candidate.
   - Keep an off-column candidate unless its line number already appears among the page's on-column candidates, or its line number is greater than (the highest on-column line number on that page) + 1.
   - Body cells are still collected for every kept candidate exactly as today (same y tolerance, x > number x). A dropped candidate's text is not lost: it stays an ordinary cell and joins the kept line at its own y.
   Update the docstring to state the rule. Commit.

2. Tests in tests/test_lines.py using hand-built cell dicts (no PDF, not marked ingest):
   - Right-aligned page: lines 10 to 12 at x=65.4 and lines 1 to 9 at x=73.2, each with a body cell at x=100 on the same y; all 12 rows come out, keys unique.
   - Same page plus a body cell "12 patients said" at x=90 on the y of line 3: there is exactly one row for line 12, and the row for line 3 contains "12 patients said".
   - Same page plus a merged cell "24 months and more" at x=117 on the y of line 5 (highest on-column line is 12): no row has line 24, and the row for line 5 contains "24 months and more".
   - Jitter kept: two-digit lines 10 to 21 at x=81.1, one-digit lines 1 to 9 at x=88.3, and line 22 as a merged cell "22 last line" at x=87.9; the row for line 22 exists with text "last line".
   Commit.

Test rules: never call pytest.skip or importorskip; keep the existing pair_cells tests passing unchanged.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
