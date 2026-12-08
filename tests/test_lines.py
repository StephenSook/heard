"""tests/test_lines.py -- tests for pipeline/lines.py.

Pure unit tests cover pair_cells and body_rows.
Integration tests (marked ingest) run docling_rows and pdftotext_rows against
the synthetic fixture PDF; they fail (not skip) if either tool is missing.
"""
from __future__ import annotations

import importlib
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.lines import Row, body_rows, gate, pair_cells

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

FIXTURE_PDF = Path(__file__).parent / "fixtures" / "fixture.pdf"


def _make_fixture_pdf() -> None:
    """Generate fixture.pdf; callers rebuild it every time."""
    from tests.fixtures.make_fixture_pdf import make_fixture_pdf

    make_fixture_pdf(FIXTURE_PDF)


# ---------------------------------------------------------------------------
# pair_cells -- pure unit tests
# ---------------------------------------------------------------------------


def test_pair_cells_basic():
    cells = [
        {"page": 1, "x": 72.0, "y": 100.0, "text": "1"},
        {"page": 1, "x": 130.0, "y": 100.0, "text": "Hello world"},
    ]
    rows = pair_cells(cells)
    assert rows == [Row(page=1, line=1, text="Hello world")]


def test_pair_cells_ignores_high_x_number():
    """A digit cell at x >= 110 is not treated as a margin number."""
    cells = [
        {"page": 1, "x": 115.0, "y": 100.0, "text": "5"},
        {"page": 1, "x": 180.0, "y": 100.0, "text": "Some text"},
    ]
    rows = pair_cells(cells)
    assert rows == []


def test_pair_cells_two_digit_number():
    cells = [
        {"page": 2, "x": 72.0, "y": 200.0, "text": "14"},
        {"page": 2, "x": 130.0, "y": 200.0, "text": "Second line"},
    ]
    rows = pair_cells(cells)
    assert rows == [Row(page=2, line=14, text="Second line")]


def test_pair_cells_no_body_cell_gives_no_row():
    """A margin number with no matching body cell produces nothing."""
    cells = [
        {"page": 1, "x": 72.0, "y": 100.0, "text": "3"},
    ]
    rows = pair_cells(cells)
    assert rows == []


def test_pair_cells_body_cells_joined_in_x_order():
    cells = [
        {"page": 1, "x": 72.0, "y": 100.0, "text": "2"},
        {"page": 1, "x": 200.0, "y": 100.0, "text": "world"},
        {"page": 1, "x": 130.0, "y": 100.0, "text": "Hello"},
    ]
    rows = pair_cells(cells)
    assert rows == [Row(page=1, line=2, text="Hello world")]


def test_pair_cells_y_tolerance():
    """Body cell within 2 pt vertically is matched; 4 pt away is not."""
    cells = [
        {"page": 1, "x": 72.0, "y": 100.0, "text": "7"},
        {"page": 1, "x": 130.0, "y": 101.5, "text": "close"},
        {"page": 1, "x": 130.0, "y": 104.0, "text": "far"},
    ]
    rows = pair_cells(cells)
    assert rows == [Row(page=1, line=7, text="close")]


def test_pair_cells_sorted_by_page_then_line():
    cells = [
        {"page": 2, "x": 72.0, "y": 100.0, "text": "3"},
        {"page": 2, "x": 130.0, "y": 100.0, "text": "page2 line3"},
        {"page": 1, "x": 72.0, "y": 100.0, "text": "1"},
        {"page": 1, "x": 130.0, "y": 100.0, "text": "page1 line1"},
    ]
    rows = pair_cells(cells)
    assert rows[0] == Row(page=1, line=1, text="page1 line1")
    assert rows[1] == Row(page=2, line=3, text="page2 line3")


# ---------------------------------------------------------------------------
# body_rows -- pure unit tests
# ---------------------------------------------------------------------------


def test_body_rows_empty_input():
    assert body_rows([]) == []


def test_body_rows_no_proceedings_no_speaker_gives_empty():
    rows = [Row(page=1, line=1, text="COVER PAGE")]
    assert body_rows(rows) == []


def test_body_rows_proceedings_marker_starts_body():
    rows = [
        Row(page=1, line=1, text="COVER"),
        Row(page=2, line=1, text="P R O C E E D I N G S"),
        Row(page=3, line=1, text="MS. WITNESS: Good morning."),
        Row(page=3, line=2, text="Thank you for having me."),
    ]
    result = body_rows(rows)
    # The PROCEEDINGS row itself is included as start
    assert any(r.page == 3 for r in result)
    assert all(r.page >= 2 for r in result)


def test_body_rows_drops_word_index():
    """Rows with page:line refs on the last pages are dropped."""
    body = [Row(page=p, line=ln, text="Some testimony text here.")
            for p in range(1, 10) for ln in range(1, 26)]
    # Add an index page at page 10
    index = [Row(page=10, line=i, text=f"word {10}:{i}") for i in range(1, 15)]
    all_rows = body + index

    result = body_rows(all_rows)
    assert all(r.page < 10 for r in result)


def test_body_rows_speaker_fallback():
    """With no PROCEEDINGS row, the first speaker label starts body."""
    rows = [
        Row(page=1, line=1, text="FRONT MATTER"),
        Row(page=2, line=1, text="DR. SAMPLE: Welcome."),
        Row(page=2, line=2, text="Thank you all."),
    ]
    result = body_rows(rows)
    assert result[0] == Row(page=2, line=1, text="DR. SAMPLE: Welcome.")


# ---------------------------------------------------------------------------
# Integration tests -- require docling and pdftotext
# ---------------------------------------------------------------------------


@pytest.mark.ingest
def test_docling_available():
    """Fail (not skip) if docling is not installed."""
    try:
        importlib.import_module("docling")
    except ImportError as exc:
        pytest.fail(f"docling not installed: {exc}")


@pytest.mark.ingest
def test_pdftotext_available():
    """Fail (not skip) if pdftotext is not on PATH."""
    if shutil.which("pdftotext") is None:
        pytest.fail("pdftotext not found on PATH; install poppler-utils")


@pytest.mark.ingest
def test_docling_pdftotext_agree_on_fixture(tmp_path):
    """docling_rows and pdftotext_rows must agree on all body lines."""
    _make_fixture_pdf()  # always rebuild: a stale copy would test old content

    from pipeline.lines import docling_rows, pdftotext_rows

    d_rows = body_rows(docling_rows(FIXTURE_PDF))
    p_rows = body_rows(pdftotext_rows(FIXTURE_PDF))

    result = gate(d_rows, p_rows)
    assert result["text_differences"] == [], (
        f"Text differences between docling and pdftotext: {result['text_differences']}"
    )
    assert result["common"] > 0, "No common rows found -- check fixture PDF"


@pytest.mark.ingest
def test_cover_page_gives_no_body_rows():
    """The cover page (page 1) should produce no body rows."""
    _make_fixture_pdf()  # always rebuild: a stale copy would test old content

    from pipeline.lines import pdftotext_rows

    all_rows = pdftotext_rows(FIXTURE_PDF)
    # Cover page is page 1; it has no line numbers
    page1_rows = [r for r in all_rows if r.page == 1]
    assert page1_rows == [], f"Expected no rows on cover page, got: {page1_rows}"


@pytest.mark.ingest
def test_word_index_page_gives_no_body_rows():
    """The word-index page (the fixture's last page) should produce rows but be dropped by body_rows."""
    _make_fixture_pdf()  # always rebuild: a stale copy would test old content

    from pipeline.lines import docling_rows, pdftotext_rows

    p_rows_all = pdftotext_rows(FIXTURE_PDF)
    d_rows_all = docling_rows(FIXTURE_PDF)

    # The fixture's word index is its last page; derive it rather than
    # hardcoding a number, so adding a front-matter page cannot break this.
    INDEX_PAGE = max(r.page for r in p_rows_all)

    p_index_rows = [r for r in p_rows_all if r.page == INDEX_PAGE]
    d_index_rows = [r for r in d_rows_all if r.page == INDEX_PAGE]

    assert len(p_index_rows) >= 20, (
        f"pdftotext returned only {len(p_index_rows)} rows on index page {INDEX_PAGE}; "
        "fixture must have >= 20 margin-numbered lines"
    )
    assert len(d_index_rows) >= 20, (
        f"docling returned only {len(d_index_rows)} rows on index page {INDEX_PAGE}; "
        "fixture must have >= 20 margin-numbered lines"
    )

    body = body_rows(p_rows_all)
    index_in_body = [r for r in body if r.page == INDEX_PAGE]
    assert index_in_body == [], (
        f"Expected word-index page {INDEX_PAGE} to be dropped by body_rows, "
        f"got: {index_in_body}"
    )


@pytest.mark.ingest
def test_planted_change_shows_up_in_gate():
    """Modifying one row's text must appear in gate text_differences."""
    rows_a = [Row(page=3, line=i, text=f"Line {i} of testimony.") for i in range(1, 26)]
    rows_b = list(rows_a)
    rows_b[4] = Row(page=3, line=5, text="CHANGED TEXT HERE.")

    result = gate(rows_a, rows_b)
    assert (3, 5) in result["text_differences"]
