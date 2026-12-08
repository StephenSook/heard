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
# normalize_text
# ---------------------------------------------------------------------------

def normalize_text(s: str) -> str:
    """Normalize typographic characters and collapse whitespace.

    U+2018/2019 -> straight apostrophe
    U+201C/201D -> straight double quote
    U+2013/2014 -> hyphen-minus
    Whitespace collapsed and stripped.
    """
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    s = re.sub(r"\s+", " ", s).strip()
    return s


# ---------------------------------------------------------------------------
# pair_cells -- pure function, no Docling import
# ---------------------------------------------------------------------------

# Pattern: optional leading digits (the margin number) followed by text.
# Group 1 = the number, Group 2 = the rest of the text.
_MERGED_RE = re.compile(r"^(\d{1,2})\s+(\S.*)$")


def pair_cells(cells: list[dict]) -> list[Row]:
    """Convert raw text cells into Row objects using margin line numbers.

    Each cell: {"page": int, "x": float, "y": float, "text": str,
                 "width": float}  (width is page width; defaults to 612)

    A margin number is:
      (a) a cell whose stripped text is 1-2 digits (value 1..28), or
      (b) a cell whose text matches ^(\\d{1,2})\\s+(\\S.*)$ (value 1..28),
          where the leading digits are the number and the rest starts the text.

    In both cases: x < 0.3 * page_width (default page_width = 612).

    The line text is any leading text from case (b) followed by all other
    cells on the same page with |y - number_y| < 3 and x > number_x,
    sorted by x and joined with single spaces, whitespace collapsed.
    """
    rows: list[Row] = []

    # Group cells by page.
    pages: dict[int, list[dict]] = {}
    for c in cells:
        pages.setdefault(c["page"], []).append(c)

    for page_no, page_cells in pages.items():
        for num_cell in page_cells:
            raw = num_cell["text"].strip()
            page_width = num_cell.get("width", 612) or 612
            x_cutoff = 0.3 * page_width
            num_x = num_cell["x"]

            if num_x >= x_cutoff:
                continue

            # Determine if this cell is a margin number (cases a or b).
            leading_text: str = ""
            if re.fullmatch(r"\d{1,2}", raw):
                # Case (a): pure number cell.
                line_no = int(raw)
                if not (1 <= line_no <= 28):
                    continue
            else:
                m = _MERGED_RE.match(raw)
                if not m:
                    continue
                line_no = int(m.group(1))
                if not (1 <= line_no <= 28):
                    continue
                leading_text = m.group(2)

            num_y = num_cell["y"]

            # Collect body cells on same page within y-tolerance.
            body_cells = [
                c for c in page_cells
                if abs(c["y"] - num_y) < 3 and c["x"] > num_x
                and c is not num_cell
            ]
            body_cells.sort(key=lambda c: c["x"])

            parts: list[str] = []
            if leading_text:
                parts.append(leading_text)
            parts.extend(c["text"] for c in body_cells)

            if not parts:
                continue

            text = re.sub(r"\s+", " ", " ".join(parts)).strip()
            rows.append(Row(page=page_no, line=line_no, text=text))

    rows.sort(key=lambda r: (r.page, r.line))
    return rows


# ---------------------------------------------------------------------------
# docling_cells / docling_rows
# ---------------------------------------------------------------------------

def docling_cells(pdf: Path) -> list[dict]:
    """Run Docling on pdf and return raw cell dicts.

    Each cell: {"page": int, "x": float, "y": float, "text": str, "width": float}
    where width is the page width in points (612 for a standard US-letter page).
    """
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
        page_width: float = pg.size.width
        for tc in pg.parsed_page.textline_cells:
            r = tc.rect.to_bottom_left_origin(page_height=page_height)
            x = min(r.r_x0, r.r_x3)
            y = (r.r_y0 + r.r_y2) / 2
            cells.append({
                "page": page_no,
                "x": x,
                "y": y,
                "text": tc.text,
                "width": page_width,
            })

    return cells


def docling_rows(pdf: Path) -> list[Row]:
    """Extract rows using Docling 2.156.0 textline cells."""
    return pair_cells(docling_cells(pdf))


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

    Keys:
      common (int)
      text_differences (list of (page, line)) -- uses normalize_text on both sides
      only_a (int)
      only_b (int)
      row_agreement (float) -- common keys / max(distinct keys in a, distinct keys in b)
      duplicates_a (int)    -- rows whose (page, line) key repeats in a
      duplicates_b (int)    -- rows whose (page, line) key repeats in b

    A transcript passes when text_differences is empty, row_agreement >= 0.98,
    duplicates_a == 0, and duplicates_b == 0.
    """
    def _dup_count(rows: list[Row]) -> int:
        seen: set = set()
        dups = 0
        for r in rows:
            key = (r.page, r.line)
            if key in seen:
                dups += 1
            else:
                seen.add(key)
        return dups

    a_map = {(r.page, r.line): r.text for r in a}
    b_map = {(r.page, r.line): r.text for r in b}

    all_keys = set(a_map) | set(b_map)
    max_keys = max(len(set(a_map)), len(set(b_map)), 1) if all_keys else 1
    if not all_keys:
        row_agreement = 0.0
    else:
        common_keys = set(a_map) & set(b_map)
        row_agreement = len(common_keys) / max(len(set(a_map)), len(set(b_map)))

    common_keys = set(a_map) & set(b_map)
    text_differences = [
        (page, line)
        for page, line in sorted(common_keys)
        if normalize_text(a_map[(page, line)]) != normalize_text(b_map[(page, line)])
    ]

    return {
        "common": len(common_keys),
        "text_differences": text_differences,
        "only_a": len(set(a_map) - set(b_map)),
        "only_b": len(set(b_map) - set(a_map)),
        "row_agreement": round(row_agreement, 4),
        "duplicates_a": _dup_count(a),
        "duplicates_b": _dup_count(b),
    }
