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

from pipeline.lines import Row, body_rows, gate, normalize_text, pair_cells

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
    """A digit cell at x >= 0.3 * page_width is not treated as a margin number."""
    # 0.3 * 612 = 183.6; x=190 is above the cutoff.
    cells = [
        {"page": 1, "x": 190.0, "y": 100.0, "text": "5", "width": 612.0},
        {"page": 1, "x": 250.0, "y": 100.0, "text": "Some text", "width": 612.0},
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


def test_pair_cells_merged_number_and_text():
    """A cell whose text is '1 and online. We know ...' becomes one row."""
    cells = [
        {"page": 1, "x": 72.0, "y": 100.0, "text": "1 and online. We know that.", "width": 612.0},
    ]
    rows = pair_cells(cells)
    assert rows == [Row(page=1, line=1, text="and online. We know that.")]


def test_pair_cells_merged_cell_followed_by_more_body():
    """Merged cell: leading text from the number cell is prepended to other body cells."""
    cells = [
        {"page": 1, "x": 72.0, "y": 100.0, "text": "5 Hello", "width": 612.0},
        {"page": 1, "x": 150.0, "y": 100.5, "text": "world", "width": 612.0},
    ]
    rows = pair_cells(cells)
    assert rows == [Row(page=1, line=5, text="Hello world")]


def test_pair_cells_separate_number_cell_still_works():
    """Separate number cell (original behavior) still functions."""
    cells = [
        {"page": 1, "x": 72.0, "y": 100.0, "text": "3", "width": 612.0},
        {"page": 1, "x": 130.0, "y": 100.0, "text": "Separate text", "width": 612.0},
    ]
    rows = pair_cells(cells)
    assert rows == [Row(page=1, line=3, text="Separate text")]


def test_pair_cells_margin_at_x144_on_612_page():
    """A margin number at x=144 on a 612-wide page (< 0.3*612=183.6) is found."""
    cells = [
        {"page": 1, "x": 144.0, "y": 100.0, "text": "7", "width": 612.0},
        {"page": 1, "x": 220.0, "y": 100.0, "text": "Some testimony", "width": 612.0},
    ]
    rows = pair_cells(cells)
    assert rows == [Row(page=1, line=7, text="Some testimony")]


def test_pair_cells_page_number_at_right_ignored():
    """A digit cell at x=522 on a 612-wide page (>= 0.3*612) is not a margin number."""
    cells = [
        {"page": 1, "x": 522.0, "y": 50.0, "text": "2", "width": 612.0},
        {"page": 1, "x": 72.0, "y": 100.0, "text": "1", "width": 612.0},
        {"page": 1, "x": 130.0, "y": 100.0, "text": "Real line", "width": 612.0},
    ]
    rows = pair_cells(cells)
    # Only the real line 1 is found; the page number at x=522 is ignored.
    assert rows == [Row(page=1, line=1, text="Real line")]


# ---------------------------------------------------------------------------
# normalize_text
# ---------------------------------------------------------------------------


def test_normalize_text_curly_apostrophe():
    """Curly apostrophe (U+2019) is treated the same as straight apostrophe."""
    assert normalize_text("don\u2019t") == normalize_text("don't")


def test_normalize_text_curly_quotes():
    """Curly double quotes are normalized to straight double quotes."""
    assert normalize_text("\u201chello\u201d") == normalize_text('"hello"')


def test_normalize_text_en_em_dash():
    """En dash and em dash are normalized to hyphen-minus."""
    assert normalize_text("2013\u20132014") == normalize_text("2013-2014")
    assert normalize_text("word\u2014word") == normalize_text("word-word")


def test_normalize_text_trailing_space():
    """Trailing space in Docling text does not cause a text difference."""
    assert normalize_text("hello world ") == normalize_text("hello world")


def test_normalize_text_changed_word_is_a_difference():
    """A genuinely changed word still shows up as different after normalization."""
    assert normalize_text("cat") != normalize_text("dog")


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


# ---------------------------------------------------------------------------
# gate -- new fields
# ---------------------------------------------------------------------------


def test_gate_curly_apostrophe_not_a_difference():
    """Curly apostrophe in one side vs straight in the other is NOT a text difference."""
    rows_a = [Row(page=1, line=1, text="don\u2019t")]
    rows_b = [Row(page=1, line=1, text="don't")]
    result = gate(rows_a, rows_b)
    assert result["text_differences"] == []


def test_gate_changed_word_is_a_difference():
    """A genuinely changed word IS a text difference."""
    rows_a = [Row(page=1, line=1, text="cat")]
    rows_b = [Row(page=1, line=1, text="dog")]
    result = gate(rows_a, rows_b)
    assert (1, 1) in result["text_differences"]


def test_gate_row_agreement_half():
    """row_agreement is 0.5 when one side has half the lines."""
    rows_a = [Row(page=1, line=i, text=f"Line {i}") for i in range(1, 5)]  # 4 rows
    rows_b = [Row(page=1, line=i, text=f"Line {i}") for i in range(1, 3)]  # 2 rows
    result = gate(rows_a, rows_b)
    assert result["row_agreement"] == 0.5


def test_gate_row_agreement_full():
    """row_agreement is 1.0 when both sides have identical keys."""
    rows = [Row(page=1, line=i, text=f"Line {i}") for i in range(1, 6)]
    result = gate(rows, list(rows))
    assert result["row_agreement"] == 1.0


def test_gate_duplicates_counted():
    """Repeated (page, line) keys are counted in duplicates_a / duplicates_b."""
    rows_a = [
        Row(page=1, line=1, text="first"),
        Row(page=1, line=1, text="duplicate"),
    ]
    rows_b = [Row(page=1, line=1, text="first")]
    result = gate(rows_a, rows_b)
    assert result["duplicates_a"] == 1
    assert result["duplicates_b"] == 0


def test_gate_no_duplicates_on_clean_data():
    rows = [Row(page=1, line=i, text=f"Line {i}") for i in range(1, 6)]
    result = gate(rows, list(rows))
    assert result["duplicates_a"] == 0
    assert result["duplicates_b"] == 0


# ---------------------------------------------------------------------------
# pair_cells -- margin-column filter (B09e)
# ---------------------------------------------------------------------------


def _make_aligned_cells():
    """12 lines: 10-12 at x=65.4 (2-digit column), 1-9 at x=73.2 (1-digit column).
    Each has a body cell at x=100 on the same y. Page width 612."""
    cells = []
    # Two-digit numbers 10, 11, 12 at x=65.4
    for ln in range(10, 13):
        y = float(ln * 20)
        cells.append({"page": 1, "x": 65.4, "y": y, "text": str(ln), "width": 612.0})
        cells.append({"page": 1, "x": 100.0, "y": y, "text": f"body {ln}", "width": 612.0})
    # One-digit numbers 1-9 at x=73.2
    for ln in range(1, 10):
        y = float(ln * 20)
        cells.append({"page": 1, "x": 73.2, "y": y, "text": str(ln), "width": 612.0})
        cells.append({"page": 1, "x": 100.0, "y": y, "text": f"body {ln}", "width": 612.0})
    return cells


def test_margin_column_all_12_rows_unique():
    """Right-aligned page: all 12 rows come out with unique (page, line) keys."""
    cells = _make_aligned_cells()
    rows = pair_cells(cells)
    assert len(rows) == 12
    keys = [(r.page, r.line) for r in rows]
    assert len(keys) == len(set(keys)), "duplicate (page, line) keys found"
    for ln in range(1, 13):
        assert any(r.line == ln for r in rows), f"line {ln} missing"


def test_margin_column_body_cell_starting_with_12():
    """'12 patients said' at x=90 on line 3 y: no duplicate line 12, line 3 has the text."""
    cells = _make_aligned_cells()
    # y of line 3 is 3*20 = 60.0
    cells.append({"page": 1, "x": 90.0, "y": 60.0, "text": "12 patients said", "width": 612.0})
    rows = pair_cells(cells)
    # Exactly one row for line 12
    line12_rows = [r for r in rows if r.line == 12]
    assert len(line12_rows) == 1, f"expected 1 row for line 12, got {len(line12_rows)}"
    # Line 3 contains the body text
    line3_rows = [r for r in rows if r.line == 3]
    assert len(line3_rows) == 1
    assert "12 patients said" in line3_rows[0].text


def test_margin_column_merged_body_cell_high_number():
    """'24 months and more' at x=117 on line 5 y: no row for line 24, line 5 has it."""
    cells = _make_aligned_cells()
    # y of line 5 is 5*20 = 100.0
    cells.append({"page": 1, "x": 117.0, "y": 100.0, "text": "24 months and more", "width": 612.0})
    rows = pair_cells(cells)
    # No row for line 24 (max on-column = 12, 24 > 12+1)
    assert not any(r.line == 24 for r in rows), "unexpected row for line 24"
    # Line 5 row contains the text
    line5_rows = [r for r in rows if r.line == 5]
    assert len(line5_rows) == 1
    assert "24 months and more" in line5_rows[0].text


def test_margin_column_jitter_off_column_next_line_kept():
    """Line 22 as merged cell at x=87.9 (off 2-digit column 81.1) is kept as max+1."""
    cells = []
    # Two-digit numbers 10-21 at x=81.1
    for ln in range(10, 22):
        y = float(ln * 20)
        cells.append({"page": 1, "x": 81.1, "y": y, "text": str(ln), "width": 612.0})
        cells.append({"page": 1, "x": 150.0, "y": y, "text": f"body {ln}", "width": 612.0})
    # One-digit numbers 1-9 at x=88.3
    for ln in range(1, 10):
        y = float(ln * 20)
        cells.append({"page": 1, "x": 88.3, "y": y, "text": str(ln), "width": 612.0})
        cells.append({"page": 1, "x": 150.0, "y": y, "text": f"body {ln}", "width": 612.0})
    # Line 22 as merged cell at x=87.9 (off-column: |87.9-81.1|=6.8 > 3, max=21, 22<=22)
    cells.append({"page": 1, "x": 87.9, "y": 440.0, "text": "22 last line", "width": 612.0})
    rows = pair_cells(cells)
    line22_rows = [r for r in rows if r.line == 22]
    assert len(line22_rows) == 1, f"expected 1 row for line 22, got {len(line22_rows)}"
    assert line22_rows[0].text == "last line"
