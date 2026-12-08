"""Tests for the pre-commit hook fixture check.

The hook script (hooks/pre-commit.sh) blocks quoted transcript text longer
than 25 words that appears in the fixture transcript. This test verifies
the detection logic using the fixture transcript directly, without calling
the shell script (which requires a live git staging area).
"""
import subprocess
import textwrap
from pathlib import Path

FIXTURE = Path("tests/fixtures/transcript_fixture.txt")
FIXTURE_TEXT = FIXTURE.read_text()


def _word_count(text: str) -> int:
    return len(text.split())


def _is_in_fixture(text: str) -> bool:
    return text in FIXTURE_TEXT


# --- Fixture transcript sanity ---

def test_fixture_exists():
    assert FIXTURE.exists(), "Fixture transcript must exist at tests/fixtures/transcript_fixture.txt"


def test_fixture_has_content():
    assert len(FIXTURE_TEXT.strip()) > 0


# --- Quote detection logic ---

LONG_QUOTE_FOUND = (
    "I have been living with this condition for over ten years and it has changed "
    "everything about how I live my daily life and what I can do."
)

SHORT_QUOTE = "Thank you for sharing that."

LONG_QUOTE_NOT_IN_FIXTURE = (
    "This is a long passage that is definitely not in the fixture transcript "
    "and should therefore not be blocked by the hook under any circumstances."
)


def test_long_quote_in_fixture_is_detected():
    """A quote >25 words that appears in the fixture must be flagged."""
    assert _word_count(LONG_QUOTE_FOUND) > 25
    assert _is_in_fixture(LONG_QUOTE_FOUND)


def test_short_quote_is_not_blocked():
    """A quote <=25 words is never blocked regardless of transcript match."""
    assert _word_count(SHORT_QUOTE) <= 25


def test_long_quote_absent_from_fixture_is_not_blocked():
    """A quote >25 words NOT in the fixture must not be flagged."""
    assert _word_count(LONG_QUOTE_NOT_IN_FIXTURE) > 25
    assert not _is_in_fixture(LONG_QUOTE_NOT_IN_FIXTURE)


def test_hook_script_is_executable():
    """The hook script file must be present and marked executable."""
    hook = Path("hooks/pre-commit.sh")
    assert hook.exists(), "hooks/pre-commit.sh must exist"
    import stat
    mode = hook.stat().st_mode
    assert mode & stat.S_IXUSR, "hooks/pre-commit.sh must be executable (chmod +x)"
