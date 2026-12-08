"""tests/test_commit_hygiene.py -- check git commit message hygiene.

Reads the full git history (CI uses fetch-depth 0).

Fails if any commit:
  - has a subject line longer than 100 characters
  - has a subject that equals exactly "type: summary" (the literal placeholder)
  - has a message body that contains "co-authored-by" (case-insensitive)

The offending short SHA is named in each failure message.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

REPO = Path(__file__).parent.parent


def _git(args: list[str]) -> str:
    return subprocess.check_output(
        ["git"] + args, cwd=REPO, text=True
    )


def _all_commits() -> list[tuple[str, str, str]]:
    """Return list of (short_sha, subject, full_body) for every commit."""
    # Get all SHAs in history.
    shas = _git(["log", "--format=%H"]).splitlines()
    commits = []
    for sha in shas:
        if not sha.strip():
            continue
        short = sha[:8]
        body = _git(["log", "-1", "--format=%B", sha])
        lines = body.splitlines()
        subject = lines[0].strip() if lines else ""
        commits.append((short, subject, body))
    return commits


def test_no_co_authored_by():
    """No commit message contains 'co-authored-by' (case-insensitive)."""
    failures = []
    for short, _subject, body in _all_commits():
        if "co-authored-by" in body.lower():
            failures.append(f"{short}: message contains 'co-authored-by'")
    assert not failures, "\n".join(failures)


def test_no_literal_type_summary_subject():
    """No commit subject equals the literal placeholder 'type: summary'."""
    failures = []
    for short, subject, _body in _all_commits():
        if subject == "type: summary":
            failures.append(f"{short}: subject is the literal placeholder 'type: summary'")
    assert not failures, "\n".join(failures)


def test_subject_not_over_100_chars():
    """No commit subject line is longer than 100 characters."""
    failures = []
    for short, subject, _body in _all_commits():
        if len(subject) > 100:
            failures.append(
                f"{short}: subject is {len(subject)} characters (max 100): {subject[:60]!r}..."
            )
    assert not failures, "\n".join(failures)
