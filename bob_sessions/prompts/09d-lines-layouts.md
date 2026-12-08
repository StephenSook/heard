Agent mode. Fix the Docling line reader and make the text gate honest, from a measured run on all 29 real transcripts. Touch only pipeline/lines.py, pipeline/build_offsets.py, tests/test_lines.py, tests/test_build_offsets.py and bob_sessions/tasks.json. Be brief: about 22 turns, no exploration.

This task is B09d. Its prompt is already at bob_sessions/prompts/09d-lines-layouts.md. Add B09d to bob_sessions/tasks.json (receipt slug 09d-lines-layouts, plan step "Step 2 (lines layouts)", prompt 09d-lines-layouts.md, mode "Agent") in its own commit. Never create, edit or delete files in bob_sessions/receipts/.

One commit per item. Write a real subject in the form "<type>: <what changed>"; never the literal words "type: summary"; body ends with the trailer "Bob-Task: B09d". No Co-authored-by line. No push. Stage named paths only.

What the 29-transcript run showed:
- Docling often puts the margin number and the line's text in ONE cell ("1 and online. We know ..."); only indented lines get a separate number cell. pair_cells only accepts separate number cells, so on 20 of 29 transcripts Docling found far fewer lines than pdftotext (one found 1,458 of 6,184).
- One transcript puts its margin numbers at x = 144 pt on a 612 pt page, past the x < 110 cutoff, so Docling found no lines at all.
- Almost every "text difference" was Docling writing ' where pdftotext writes the curly U+2019 (also curly double quotes and en dashes), plus a trailing space in Docling text.
- gate() only compares lines both extractors found, so "0 differences" passed transcripts where Docling missed three quarters of the lines.

1. pipeline/lines.py
   - docling_cells(pdf: Path) -> list[dict]: the Docling conversion now in docling_rows, returning cells {"page", "x", "y", "text", "width"} (width = the page width). docling_rows(pdf) = pair_cells(docling_cells(pdf)).
   - pair_cells(cells): a margin number is either (a) a cell whose stripped text is 1 or 2 digits with value 1 to 28, or (b) a cell whose text matches ^(\d{1,2})\s+(\S.*)$ with value 1 to 28 (the number is split off and the rest starts the line text); in both cases x < 0.3 times the cell's width (612 when width is missing). The line text is that leading text (case b) followed by every other cell on the same page with |y - number y| < 3 and x greater than the number's x, sorted by x, joined with single spaces, whitespace collapsed and stripped. A page-number cell far to the right is never a margin number.
   - normalize_text(s: str) -> str: U+2018 and U+2019 become ', U+201C and U+201D become ", U+2013 and U+2014 become -, whitespace collapsed and stripped.
   - gate(a, b): text_differences compares normalize_text of both sides; add row_agreement = common keys / max(distinct keys in a, distinct keys in b) (0.0 when both are empty), duplicates_a and duplicates_b (rows whose (page, line) key repeats inside one list, as happens on condensed multi-page layouts).
   Commit.

2. pipeline/build_offsets.py
   - Cache Docling cells, not rows: cache_dir/<meeting_id>.cells.json holds the docling_cells list; rows come from pair_cells(cached cells), so a pairing change never needs a new conversion. A cache that does not parse as a list of cell dicts is rebuilt.
   - Gates add row_agreement, duplicates_docling and duplicates_pdftotext. passed also requires row_agreement >= 0.98 and both duplicate counts == 0.
   - When a meeting errors or is skipped for missing timing, also remove any existing data/offsets/<meeting_id>.jsonl, as already happens when it fails its gates.
   Commit.

3. Tests (synthetic cells and text only): a merged number-and-text cell becomes one row with the right line number and text; a separate number cell still works; margin numbers at x = 144 on a 612-wide page are found; a page-number cell at x = 522 is ignored; Docling text ending in a space equals the pdftotext text; a straight versus curly apostrophe is not a text difference but a changed word is; row_agreement is 0.5 when one side has half the lines; repeated (page, line) keys are counted; build_meeting fails a meeting whose row_agreement is under 0.98 and writes no offsets file; the cells cache is written and reused. Commit.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B09d receipt; do not work around it. Reply with the commit list and the test count.
