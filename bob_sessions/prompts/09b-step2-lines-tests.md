Agent mode. Finish Step 2b (B09 stopped at its cost cap after pipeline/lines.py). Touch only the files named here. Be brief: about 20 turns, no exploration.

This task is B09b (already registered in bob_sessions/tasks.json). Never create, edit or delete files in bob_sessions/receipts/. One commit per item. Subject "type: summary"; body ends with the trailer "Bob-Task: B09b". No Co-authored-by line. No push. Stage named paths only.

pipeline/lines.py already works: on a real 325-page transcript Docling and pdftotext agree on 5,652 lines with 0 text differences. Do not change it unless a test below proves a bug.

1. tests/fixtures/make_fixture_pdf.py already exists untracked from the last run; finish it if needed (synthetic text only, fpdf2): cover page, a page with "P R O C E E D I N G S", two body pages with margin line numbers 1 to 25 at about x = 72 pt (one page with a single space after the number), labels "MS. EXAMPLE:" and "DR. SAMPLE:", and a last word-index page of entries like "health 12:3 14:7". Then tests/test_lines.py: pure tests of pair_cells and body_rows (no marker); and @pytest.mark.ingest tests (they must fail, not skip, if docling or pdftotext is missing) that docling_rows and pdftotext_rows agree on the fixture (gate text_differences empty), that the cover and word-index pages give no body rows, and that a planted one-word change shows up in gate text_differences. Commit both files.

2. .github/workflows/ci.yml: python-tests runs pytest -m "not ingest"; add a job ingest-tests on ubuntu-24.04 (actions/checkout@v4 with fetch-depth 0, Python 3.12, sudo apt-get install -y poppler-utils, pip install -r requirements.txt -r requirements-ingest.txt, pytest -m ingest). Commit.

3. pipeline/fetch.py: keep each attempt's failure reason in error (exception type and message, or "not a PDF: <first 8 bytes>"), and set source to "wayback" when the URL that succeeded is on web.archive.org. Add tests to tests/test_fetch.py. Commit.

Run .venv/bin/python -m pytest -q before the last commit. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
