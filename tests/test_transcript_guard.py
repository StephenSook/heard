"""tests/test_transcript_guard.py -- the guard that keeps transcript text out of git.

Unit tests use synthetic tokens. Ingest tests build the synthetic fixture PDF
into a temp dir and take their 26-word runs from the fixture's own tokens at
test time, so no word count is ever typed by hand. Nothing here skips.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline.timing import tokens
from pipeline.transcript_guard import find_runs, transcript_tokens, window_set

REPO_ROOT = Path(__file__).parent.parent

# 40 synthetic words, all different, so every window is unique.
_WORDS = (
    "alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima "
    "mike november oscar papa quebec romeo sierra tango uniform victor whiskey "
    "xray yankee zulu one two three four five six seven eight nine ten eleven "
    "twelve thirteen fourteen"
).split()


def _windows_from(text: str) -> set[str]:
    return window_set(tokens(text))


# ---------------------------------------------------------------------------
# Unit tests (no PDF)
# ---------------------------------------------------------------------------

def test_26_word_run_found_25_not():
    windows = _windows_from(" ".join(_WORDS))
    assert find_runs(" ".join(_WORDS[5:31]), windows) == 1
    assert find_runs(" ".join(_WORDS[5:30]), windows) == 0


def test_case_punctuation_and_line_break_do_not_hide_a_run():
    windows = _windows_from(" ".join(_WORDS))
    run = _WORDS[3:29]
    disguised = ", ".join(w.upper() if i % 2 else w.title() for i, w in enumerate(run[:13]))
    disguised += ".\n" + " -- ".join(run[13:]) + "!"
    assert find_runs(disguised, windows) == 1


def test_curly_and_straight_apostrophes_match():
    # The transcript writes a curly apostrophe; the staged copy a straight one.
    source = "I’m " + " ".join(_WORDS[:30])
    staged = "I'm " + " ".join(_WORDS[:25])
    assert find_runs(staged, _windows_from(source)) == 1


def test_clean_text_passes():
    windows = _windows_from(" ".join(_WORDS))
    assert find_runs("This sentence shares no long run with the source at all.", windows) == 0


# ---------------------------------------------------------------------------
# Ingest tests (fixture PDF and pdftotext)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def fixture_pdf(tmp_path_factory) -> Path:
    # Imported here: fpdf is an ingest-only dependency.
    from tests.fixtures.make_fixture_pdf import make_fixture_pdf

    path = tmp_path_factory.mktemp("guard") / "raw" / "fixture.pdf"
    path.parent.mkdir()
    make_fixture_pdf(path)
    return path


@pytest.fixture(scope="module")
def fixture_toks(fixture_pdf, tmp_path_factory) -> list[str]:
    toks = transcript_tokens(fixture_pdf, tmp_path_factory.mktemp("cache"))
    assert len(toks) >= 60, f"fixture body too short for these tests: {len(toks)} tokens"
    return toks


def _guard(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pipeline.transcript_guard", *args],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )


@pytest.mark.ingest
def test_fixture_run_found_with_case_punctuation_and_line_break(fixture_toks):
    windows = window_set(fixture_toks)
    run = fixture_toks[20:46]
    disguised = " ".join(w.title() for w in run[:12]) + ",\n" + ". ".join(run[12:])
    assert find_runs(disguised, windows) >= 1
    assert find_runs(" ".join(fixture_toks[20:45]), windows) == 0


@pytest.mark.ingest
def test_token_cache_written_and_reused(fixture_pdf, tmp_path):
    cache = tmp_path / "cache"
    first = transcript_tokens(fixture_pdf, cache)
    cache_file = cache / f"{fixture_pdf.stem}.tokens.json"
    assert json.loads(cache_file.read_text()) == first
    cache_file.write_text(json.dumps(["sentinel"]))
    assert transcript_tokens(fixture_pdf, cache) == ["sentinel"]


@pytest.mark.ingest
def test_cli_exit_codes(fixture_pdf, fixture_toks, tmp_path):
    planted = tmp_path / "planted.md"
    planted.write_text("Notes.\n" + " ".join(fixture_toks[30:56]) + "\n")
    clean = tmp_path / "clean.md"
    clean.write_text("Nothing from any transcript here.\n")
    raw = str(fixture_pdf.parent)
    cache = str(tmp_path / "cache")

    hit = _guard(["--raw-dir", raw, "--cache-dir", cache, str(planted)])
    assert hit.returncode == 1, hit.stdout + hit.stderr
    assert "transcript runs of 26+ words" in hit.stdout

    ok = _guard(["--raw-dir", raw, "--cache-dir", cache, str(clean)])
    assert ok.returncode == 0, ok.stdout + ok.stderr

    empty = tmp_path / "empty_raw"
    empty.mkdir()
    skipped = _guard(["--raw-dir", str(empty), "--cache-dir", cache, str(planted)])
    assert skipped.returncode == 0
    assert "skipped" in skipped.stdout
