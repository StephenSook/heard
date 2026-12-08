"""Tests for the pre-commit hook.

Runs the real hooks/pre-commit.sh in a temporary git repository to verify
that it correctly blocks quoted transcript text longer than 25 words.
"""
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
HOOK_SRC = REPO_ROOT / "hooks" / "pre-commit.sh"
FIXTURE_SRC = REPO_ROOT / "tests" / "fixtures" / "transcript_fixture.txt"

LONG_QUOTE_IN_FIXTURE = (
    "I have been living with this condition for over ten years and it has changed "
    "everything about how I live my daily life and what I can do."
)
LONG_QUOTE_NOT_IN_FIXTURE = (
    "This is a long passage that is definitely not present in the fixture transcript "
    "and should therefore never be blocked by the pre-commit hook under any circumstances whatsoever."
)
SHORT_QUOTE = "Thank you for sharing that."


def _setup_repo(tmp_path: Path) -> Path:
    """Initialise a bare git repo in tmp_path and install the hook."""
    subprocess.check_call(["git", "init", "-q"], cwd=tmp_path)
    subprocess.check_call(
        ["git", "config", "user.email", "test@example.com"], cwd=tmp_path
    )
    subprocess.check_call(
        ["git", "config", "user.name", "Test"], cwd=tmp_path
    )
    # Copy hook to hooks/ subdir (the hook reads FIXTURE_TRANSCRIPT relative to cwd).
    hook_dir = tmp_path / "hooks"
    hook_dir.mkdir()
    dest_hook = hook_dir / "pre-commit.sh"
    shutil.copy(HOOK_SRC, dest_hook)
    dest_hook.chmod(dest_hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP)

    # Copy fixture to tests/fixtures/ so the hook can find it.
    fixture_dir = tmp_path / "tests" / "fixtures"
    fixture_dir.mkdir(parents=True)
    shutil.copy(FIXTURE_SRC, fixture_dir / "transcript_fixture.txt")

    # Create an initial commit so the repo is non-empty.
    readme = tmp_path / "README.md"
    readme.write_text("init\n")
    subprocess.check_call(["git", "add", "README.md"], cwd=tmp_path)
    subprocess.check_call(
        ["git", "commit", "-q", "-m", "init"], cwd=tmp_path
    )
    return tmp_path


def _run_hook(repo: Path, staged_file: Path, content: str) -> int:
    """Write content to staged_file, stage it, and run the hook. Return exit code."""
    staged_file.write_text(content + "\n")
    subprocess.check_call(["git", "add", staged_file.name], cwd=repo)
    result = subprocess.run(
        ["bash", str(repo / "hooks" / "pre-commit.sh")],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    return result.returncode


# ---------------------------------------------------------------------------
# Real-hook integration tests
# ---------------------------------------------------------------------------

def test_long_quote_in_fixture_blocked(tmp_path):
    """A file with a long quote from the fixture must cause the hook to exit 1."""
    repo = _setup_repo(tmp_path)
    content = f'Some text.\n"{LONG_QUOTE_IN_FIXTURE}"\nMore text.'
    code = _run_hook(repo, repo / "check.txt", content)
    assert code == 1, "Hook should have exited 1 for a long quote found in the fixture"


def test_long_quote_not_in_fixture_allowed(tmp_path):
    """A long quote NOT in the fixture must allow the hook to exit 0."""
    repo = _setup_repo(tmp_path)
    content = f'Some text.\n"{LONG_QUOTE_NOT_IN_FIXTURE}"\nMore text.'
    code = _run_hook(repo, repo / "check.txt", content)
    assert code == 0, "Hook should have exited 0 for a long quote absent from the fixture"


def test_short_quote_allowed(tmp_path):
    """A short quote (<=25 words) must always be allowed even if in the fixture."""
    repo = _setup_repo(tmp_path)
    content = f'Some text.\n"{SHORT_QUOTE}"\nMore text.'
    code = _run_hook(repo, repo / "check.txt", content)
    assert code == 0, "Hook should have exited 0 for a short quote"


# ---------------------------------------------------------------------------
# Executable-bit test (kept from previous suite)
# ---------------------------------------------------------------------------

def test_hook_script_is_executable():
    """The hook script file must be present and marked executable."""
    assert HOOK_SRC.exists(), "hooks/pre-commit.sh must exist"
    mode = HOOK_SRC.stat().st_mode
    assert mode & stat.S_IXUSR, "hooks/pre-commit.sh must be executable (chmod +x)"


# ---------------------------------------------------------------------------
# Transcript guard (guard 2): real transcript PDFs present in data/raw/
# ---------------------------------------------------------------------------

def _setup_guard_repo(tmp_path: Path) -> Path:
    """A temp repo with the hook, the pipeline package, a fixture PDF in data/raw/
    and .venv/bin/python pointing at this interpreter (CI has no .venv)."""
    import sys

    from tests.fixtures.make_fixture_pdf import make_fixture_pdf  # ingest-only dep

    repo = _setup_repo(tmp_path)
    shutil.copytree(REPO_ROOT / "pipeline", repo / "pipeline",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (repo / "data" / "raw").mkdir(parents=True)
    make_fixture_pdf(repo / "data" / "raw" / "fixture.pdf")
    (repo / ".venv" / "bin").mkdir(parents=True)
    (repo / ".venv" / "bin" / "python").symlink_to(sys.executable)
    return repo


def _fixture_run(repo: Path, start: int, length: int) -> str:
    from pipeline.transcript_guard import transcript_tokens

    toks = transcript_tokens(repo / "data" / "raw" / "fixture.pdf", repo / "scratch-cache")
    assert len(toks) >= start + length
    return " ".join(toks[start:start + length])


@pytest.mark.ingest
def test_guard_blocks_unquoted_26_word_transcript_run(tmp_path):
    repo = _setup_guard_repo(tmp_path)
    run = _fixture_run(repo, 15, 26)
    # No double quotes, so guard 1 cannot match it; only guard 2 can block it.
    code = _run_hook(repo, repo / "notes.md", "Notes.\n" + run.upper() + "\nEnd.")
    assert code == 1, "the transcript guard should block a 26-word transcript run"


@pytest.mark.ingest
def test_guard_allows_25_word_run_and_clean_file(tmp_path):
    repo = _setup_guard_repo(tmp_path)
    assert _run_hook(repo, repo / "short.md", _fixture_run(repo, 15, 25)) == 0
    assert _run_hook(repo, repo / "clean.md", "Nothing from any transcript.") == 0
