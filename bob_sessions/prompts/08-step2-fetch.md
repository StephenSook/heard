Agent mode. Step 2a: transcript fetch. Small task: create only the files named here. Keep it to about 25 turns.

This task is B08. Its prompt is already at bob_sessions/prompts/08-step2-fetch.md. Add B08 to bob_sessions/tasks.json (receipt slug 08-step2-fetch, plan step "Step 2 (fetch)", prompt 08-step2-fetch.md). Never create, edit or delete files in bob_sessions/receipts/.

One commit per item. Subject "type: summary"; body ends with the trailer "Bob-Task: B08". No Co-authored-by line. No push. Stage named paths only.

1. pipeline/fetch.py with `fetch_all(manifest: Path, out_dir: Path, opener=None, pause_s: float = 2.0) -> list[dict]` and a `main()` (python -m pipeline.fetch). For each row of data/meetings.csv (columns meeting_id, condition, date, video_ids, transcript_pdf_url, transcript_pages):
   - Skip a row whose out_dir/<meeting_id>.pdf already exists and starts with %PDF-.
   - Try the transcript_pdf_url first, then the Wayback raw form https://web.archive.org/web/2026id_/<transcript_pdf_url>.
   - Check content, not status: accept only bytes that start with %PDF- and are at least 10,000 bytes. Never write a file for a failed fetch; write to a .part file and rename only after the check passes.
   - Pause pause_s seconds between network requests. User-Agent "heard-ingest/0.1". Timeout 60 s.
   - Return one dict per meeting: meeting_id, source ("fda" | "wayback" | "cached" | "failed"), bytes, sha256, error.
   - main() writes data/transcripts.sha256 (lines "<sha256>  <meeting_id>.pdf", sorted, committed) and prints one line per meeting; exit code 1 if any meeting failed.
   `opener` is injectable (a callable url -> bytes that raises on HTTP errors) so tests never touch the network.
2. tests/test_fetch.py with a fake opener: (a) a good PDF is written and hashed; (b) an HTML page served with success is rejected and no file exists afterwards; (c) a failing fda.gov URL falls back to Wayback; (d) a cached valid file is not re-fetched; (e) both sources failing gives source "failed" and no file.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B08 receipt after this run; do not work around that test or touch receipts. Reply with the commit list and the test count.
