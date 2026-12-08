"""pipeline/lines.py -- extract line-numbered rows from FDA PFDD transcripts.

Row(page, line, text) where page is the 1-based PDF page index.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Row:
    page: int
    line: int
    text: str


# ---------------------------------------------------------------------------
# pair_cells -- pure function, no Docling import
# ---------------------------------------------------------------------------

def pair_cells(cells: list[dict]) -> list[Row]:
    """Convert raw text cells into Row objects using margin line numbers.

    Each cell: {"page": int, "x": float, "y": float, "text": str}
    A margin number cell: 1-2 digit text, x < 110.
    """
    rows: list[Row] = []

    # Group cells by page.
    pages: dict[int, list[dict]] = {}
    for c in cells:
        pages.setdefault(c["page"], []).append(c)

    for page_no, page_cells in pages.items():
        # Find margin number cells.
        for num_cell in page_cells:
            if not re.fullmatch(r"\d{1,2}", num_cell["text"].strip()):
                continue
            if num_cell["x"] >= 110:
                continue
            line_no = int(num_cell["text"].strip())
            num_y = num_cell["y"]
            num_x = num_cell["x"]

            # Collect body cells on same page within y-tolerance.
            body_cells = [
                c for c in page_cells
                if abs(c["y"] - num_y) < 3 and c["x"] > num_x
                and c is not num_cell
            ]
            if not body_cells:
                continue

            body_cells.sort(key=lambda c: c["x"])
            text = " ".join(c["text"] for c in body_cells)
            rows.append(Row(page=page_no, line=line_no, text=text))

    rows.sort(key=lambda r: (r.page, r.line))
    return rows


# ---------------------------------------------------------------------------
# docling_rows
# ---------------------------------------------------------------------------

def docling_rows(pdf: Path) -> list[Row]:
    """Extract rows using Docling 2.156.0 textline cells."""
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    opts = PdfPipelineOptions(
        do_ocr=False,
        do_table_structure=False,
        generate_parsed_pages=True,
    )
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
    )
    result = converter.convert(str(pdf))

    cells: list[dict] = []
    for pg in result.pages:
        page_no: int = pg.page_no  # 1-based
        page_height: float = pg.size.height
        for tc in pg.parsed_page.textline_cells:
            r = tc.rect.to_bottom_left_origin(page_height=page_height)
            # r has attributes r_x0, r_y0, r_x1, r_y1, r_x2, r_y2, r_x3, r_y3
            # (corners: bottom-left, bottom-right, top-right, top-left in BL origin)
            x = min(r.r_x0, r.r_x3)
            y = (r.r_y0 + r.r_y2) / 2
            cells.append({"page": page_no, "x": x, "y": y, "text": tc.text})

    return pair_cells(cells)


# ---------------------------------------------------------------------------
# pdftotext_rows
# ---------------------------------------------------------------------------

def pdftotext_rows(pdf: Path) -> list[Row]:
    """Extract rows using pdftotext -layout."""
    result = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True,
        check=True,
    )
    raw_text = result.stdout.decode("utf-8", errors="replace")

    # Pages are split by form feed (0x0C).
    page_texts = raw_text.split("\f")

    rows: list[Row] = []
    pattern = re.compile(r"^\s{0,4}(\d{1,2})\s+(\S.*)$")

    for idx, page_text in enumerate(page_texts):
        page_no = idx + 1
        for line in page_text.splitlines():
            m = pattern.match(line)
            if m:
                line_no = int(m.group(1))
                if 1 <= line_no <= 28:
                    text = re.sub(r"\s+", " ", m.group(2)).strip()
                    rows.append(Row(page=page_no, line=line_no, text=text))

    rows.sort(key=lambda r: (r.page, r.line))
    return rows


# ---------------------------------------------------------------------------
# body_rows
# ---------------------------------------------------------------------------

_SPEAKER_LABEL_RE = re.compile(
    r"^(?:MR|MS|MRS|DR|MISS|MX)\.\s+[A-Z]"
    r"|^[A-Z][A-Z\s]+:"
)


def body_rows(rows: list[Row]) -> list[Row]:
    """Drop front matter and back-of-book word index."""
    if not rows:
        return []

    # --- Drop front matter ---
    start_idx = None
    for i, row in enumerate(rows):
        if "PROCEEDINGS" in row.text.replace(" ", "").upper():
            start_idx = i
            break
    if start_idx is None:
        for i, row in enumerate(rows):
            if _SPEAKER_LABEL_RE.match(row.text):
                start_idx = i
                break
    if start_idx is None:
        return []

    rows = rows[start_idx:]

    # --- Drop back-of-book word index ---
    # Find the first page in the last third with >= 30% rows having page:line refs.
    if not rows:
        return rows

    all_pages = sorted({r.page for r in rows})
    if not all_pages:
        return rows

    total_pages = len(all_pages)
    cutoff_idx = max(0, int(total_pages * 2 / 3))
    last_third_pages = set(all_pages[cutoff_idx:])

    _REF_RE = re.compile(r"\b\d{1,3}:\d{1,2}\b")
    index_start_page = None

    for page_no in sorted(last_third_pages):
        page_rows = [r for r in rows if r.page == page_no]
        if not page_rows:
            continue
        ref_count = sum(1 for r in page_rows if _REF_RE.search(r.text))
        if ref_count / len(page_rows) >= 0.30:
            index_start_page = page_no
            break

    if index_start_page is not None:
        rows = [r for r in rows if r.page < index_start_page]

    return rows


# ---------------------------------------------------------------------------
# gate
# ---------------------------------------------------------------------------

def gate(a: list[Row], b: list[Row]) -> dict:
    """Compare two row lists; return agreement statistics.

    Keys: common (int), text_differences (list of (page, line)),
    only_a (int), only_b (int).
    A transcript passes when text_differences is empty.
    """
    a_map = {(r.page, r.line): r.text for r in a}
    b_map = {(r.page, r.line): r.text for r in b}

    common_keys = set(a_map) & set(b_map)
    text_differences = [
        (page, line)
        for page, line in sorted(common_keys)
        if re.sub(r"\s+", " ", a_map[(page, line)]).strip()
        != re.sub(r"\s+", " ", b_map[(page, line)]).strip()
    ]

    return {
        "common": len(common_keys),
        "text_differences": text_differences,
        "only_a": len(set(a_map) - set(b_map)),
        "only_b": len(set(b_map) - set(a_map)),
    }
