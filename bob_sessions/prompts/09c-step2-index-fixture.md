Agent mode. One failing test to fix. Touch only tests/fixtures/make_fixture_pdf.py, tests/test_lines.py and bob_sessions/tasks.json. Be brief: about 12 turns.

This task is B09c. Its prompt is already at bob_sessions/prompts/09c-step2-index-fixture.md. B09c is already registered in bob_sessions/tasks.json. Never touch bob_sessions/receipts/. One commit. Write a real subject such as "test: give the fixture word index margin line numbers" (do not write the words "type: summary"). Body ends with the trailer "Bob-Task: B09c". No Co-authored-by line. No push.

The bug: test_word_index_page_gives_no_body_rows treats the highest page that has rows as the word-index page. The fixture's index page has no margin line numbers, so it produces no rows and the test ends up checking a body page. In real transcripts the index page does produce rows (lines start with numbers), which is why body_rows drops it.

Fix: on the fixture's word-index page, print margin line numbers 1 to 25 at the same x as the body pages, each followed by concordance text such as "health 12:3 14:7 pain 13:2". In the test, use the fixture's known index page number, first assert that pdftotext_rows and docling_rows each return at least 20 rows on that page (so the check cannot pass on nothing), then assert body_rows keeps none of them. tests/fixtures/make_fixture_pdf.py has an uncommitted edit from the last run (switching to pdf.text); keep it if the tests pass with it, otherwise revert it. Do not change pipeline/lines.py.

Run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt until the runner adds the receipt. Reply with the commit and the test count.
