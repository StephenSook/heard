"""tests/test_commit_hygiene.py -- check git commit message hygiene.

Reads the full git history (CI uses fetch-depth 0).

Fails if any commit:
  - has a subject line longer than 100 characters
  - has a subject that equals exactly "type: summary" (the literal placeholder)
  - has a "Co-authored-by:" trailer line (case-insensitive)
  - has a "Generated with" attribution line (case-insensitive)
Both rules match whole lines, so a commit message may still mention the
words in prose (for example when it describes this test).

The offending short SHA is named in each failure message.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).parent.parent


def _git(args: list[str]) -> str:
    return subprocess.check_output(
        ["git"] + args, cwd=REPO, text=True
    )


def _all_commits() -> list[tuple[str, str, str]]:
    """Return list of (short_sha, subject, full_body) for every commit."""
    out = _git(["log", "--format=%H%x00%B%x01"])
    commits = []
    for record in out.split("\x01"):
        record = record.strip("\n")
        if not record.strip():
            continue
        sha, _, body = record.partition("\x00")
        lines = body.splitlines()
        subject = lines[0].strip() if lines else ""
        commits.append((sha.strip()[:8], subject, body))
    return commits


_CO_AUTHOR_LINE = re.compile(r"^\s*co-authored-by\s*:", re.IGNORECASE | re.MULTILINE)
_GENERATED_LINE = re.compile(r"^\W*generated with\b", re.IGNORECASE | re.MULTILINE)


def test_no_co_authored_by():
    """No commit message has a Co-authored-by trailer line."""
    failures = []
    for short, _subject, body in _all_commits():
        if _CO_AUTHOR_LINE.search(body):
            failures.append(f"{short}: message has a Co-authored-by trailer line")
    assert not failures, "\n".join(failures)


def test_no_generated_with_line():
    """No commit message has a 'Generated with' attribution line."""
    failures = []
    for short, _subject, body in _all_commits():
        if _GENERATED_LINE.search(body):
            failures.append(f"{short}: message has a 'Generated with' line")
    assert not failures, "\n".join(failures)


def test_trailer_patterns_match_lines_not_prose():
    """The patterns catch real trailer lines and ignore prose mentions."""
    assert _CO_AUTHOR_LINE.search("feat: x\n\nCo-Authored-By: A <a@b>")
    assert _CO_AUTHOR_LINE.search("feat: x\n\n  co-authored-by:A")
    assert not _CO_AUTHOR_LINE.search("evidence: x\n\na planted Co-authored-by commit turns it red")
    assert _GENERATED_LINE.search("feat: x\n\n\U0001F916 Generated with [Claude Code](https://x)")
    assert not _GENERATED_LINE.search("docs: x\n\nthe table is generated with a script")


def test_no_literal_type_summary_subject():
    """No commit subject equals the literal placeholder 'type: summary'."""
    failures = []
    for short, subject, _body in _all_commits():
        if subject == "type: summary":
            failures.append(f"{short}: subject is the literal placeholder 'type: summary'")
    assert not failures, "\n".join(failures)


# Pushed commits whose subject breaks the limit. Public history is never rewritten,
# so each one is named here with its length, and the rule still holds for every
# other commit, including all future ones.
KNOWN_LONG_SUBJECTS = {
    "53c1969e": 110,  # B23 (Bob), pushed 2026-12-08 before this test ran on it
}


def test_known_long_subjects_are_real_and_exact():
    """Every exception names a real commit whose subject has exactly the recorded length."""
    subjects = {short: subject for short, subject, _body in _all_commits()}
    for short, length in KNOWN_LONG_SUBJECTS.items():
        assert short in subjects, f"{short} is not a commit in this history"
        assert len(subjects[short]) == length, f"{short}: subject length changed"


def test_subject_not_over_100_chars():
    """No commit subject line is longer than 100 characters."""
    failures = []
    for short, subject, _body in _all_commits():
        if len(subject) > 100 and KNOWN_LONG_SUBJECTS.get(short) != len(subject):
            failures.append(
                f"{short}: subject is {len(subject)} characters (max 100): {subject[:60]!r}..."
            )
    assert not failures, "\n".join(failures)
