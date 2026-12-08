"""tests/fixtures/make_fixture_pdf.py -- generate a synthetic court-transcript-style PDF.

Usage:
    python tests/fixtures/make_fixture_pdf.py [output_path]

The PDF uses only synthetic text; it never contains real transcript text.
"""
from __future__ import annotations

import sys
from pathlib import Path

from fpdf import FPDF


# PDF page dimensions in points (letter, 612 x 792).
PAGE_W = 612
PAGE_H = 792
MARGIN_LEFT = 72  # ~1 inch; this is where line numbers appear

# pdftotext -layout uses a ~18 pt/column grid for Courier 11pt.
# A line number at x=72 pt (column 0) uses 1-2 columns for 1-2 digit numbers.
# Body text must start >= column 3 (x >= 126 pt) to guarantee at least one space
# after a two-digit margin number in -layout output.
# The number cell x=72 satisfies x < 110 for pair_cells.

# Body text starts further right.
BODY_X = 126  # ~1.75 inch; guarantees >= 1 space after 2-digit numbers in -layout


def make_fixture_pdf(output_path: Path) -> None:
    # unit="pt" so all coordinates are in points.
    pdf = FPDF(unit="pt", format="letter")
    pdf.set_auto_page_break(False)

    # -------------------------------------------------------------------
    # Page 1: cover page (no line numbers)
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=14)
    # Use pdf.text() so each string is a separate PDF text object.
    pdf.text(180, 300, "ADVISORY COMMITTEE MEETING")
    pdf.text(220, 330, "Patient-Focused Drug Development")
    pdf.text(260, 360, "Synthetic Condition Study Day")

    # -------------------------------------------------------------------
    # Page 2: roster / appearances page (front matter, line-numbered)
    # Lists one FDA staff member so segment() can build its staff roster.
    # Docling only produces rows for line-numbered cells, so we include
    # margin line numbers here just as the body pages do.
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=11)
    # Header at top (not line-numbered -- Docling may skip it, that is fine)
    pdf.text(180, 60, "FDA STAFF")
    # Line-numbered name and affiliation rows so pair_cells can parse them.
    roster_lines = [
        "Dr. Sample",
        "CDER, FDA",
    ]
    for i, text in enumerate(roster_lines):
        line_no = i + 1
        y_pt = 100 + i * 24
        pdf.text(MARGIN_LEFT, y_pt, str(line_no))
        pdf.text(BODY_X, y_pt, text)

    # -------------------------------------------------------------------
    # Page 3: PROCEEDINGS header page (no body lines)
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=14)
    # Spaced-out "P R O C E E D I N G S" so body_rows can detect it.
    pdf.text(180, 380, "P R O C E E D I N G S")

    # -------------------------------------------------------------------
    # Page 4: body page -- ONE space between number and text
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=11)

    body_lines_p3 = [
        "MS. EXAMPLE: Good morning, everyone.",
        "My name is Ms. Example and I am here",
        "to share my experience with this condition.",
        "It has been a long journey for my family.",
        "We first noticed symptoms about five years ago.",
        "The initial diagnosis took almost two years.",
        "During that time we visited many specialists.",
        "Each one had a different opinion about treatment.",
        "We finally found a care team that helped us.",
        "DR. SAMPLE: Thank you for sharing that.",
        "We appreciate your courage in speaking today.",
        "Your testimony will inform our research priorities.",
        "PARTICIPANT ONE: I would like to add something.",
        "My experience mirrors what Ms. Example described.",
        "The diagnostic delay was the hardest part.",
        "We lost precious time that could have been used.",
        "Early intervention matters enormously in this case.",
        "MS. EXAMPLE: Exactly, that is my key point.",
        "Every month of delay has real consequences.",
        "Families need faster access to diagnosis.",
        "DR. SAMPLE: We will take that under advisement.",
        "Are there other participants who wish to speak.",
        "PARTICIPANT TWO: Yes, I would like to speak.",
        "My child was diagnosed at age three.",
        "The treatment options were very limited then.",
    ]
    assert len(body_lines_p3) == 25

    line_height_pt = 24
    start_y = 100

    for i, text in enumerate(body_lines_p3):
        line_no = i + 1
        y_pt = start_y + i * line_height_pt

        # pdf.text(x, y, s) uses pt coords; y is distance from top of page.
        pdf.text(MARGIN_LEFT, y_pt, str(line_no))
        pdf.text(BODY_X, y_pt, text)

    # -------------------------------------------------------------------
    # Page 5: body page -- multiple spaces (wider gap) between number and text
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=11)

    body_lines_p4 = [
        "Now we have more options available to us.",
        "MS. EXAMPLE: The research has improved greatly.",
        "We are grateful for the progress made so far.",
        "DR. SAMPLE: What side effects concern you most.",
        "PARTICIPANT ONE: Fatigue is the main issue.",
        "It affects daily activities significantly.",
        "Children miss school because of fatigue.",
        "Adults cannot work during flare periods.",
        "The economic burden on families is substantial.",
        "MS. EXAMPLE: Insurance coverage is also a barrier.",
        "Many treatments are not covered adequately.",
        "We spend thousands of dollars out of pocket.",
        "DR. SAMPLE: That feedback is very important.",
        "Cost barriers affect treatment adherence.",
        "We will include this in our recommendations.",
        "PARTICIPANT TWO: Please prioritize patient access.",
        "Geographic barriers also limit our options.",
        "Rural families have fewer specialist choices.",
        "Telehealth has helped but is not sufficient.",
        "MS. EXAMPLE: We need dedicated treatment centers.",
        "Centers that specialize in this condition only.",
        "DR. SAMPLE: Thank you all for your testimony.",
        "This concludes the patient panel session.",
        "We will reconvene after a short break.",
        "PARTICIPANT ONE: Thank you for listening.",
    ]
    assert len(body_lines_p4) == 25

    # Use a larger gap (single space) between number and text: body at BODY_X+18.
    body_x2 = BODY_X + 18
    for i, text in enumerate(body_lines_p4):
        line_no = i + 1
        y_pt = start_y + i * line_height_pt

        pdf.text(MARGIN_LEFT, y_pt, str(line_no))
        pdf.text(body_x2, y_pt, text)

    # -------------------------------------------------------------------
    # Page 6: word index (back-of-book; should be dropped by body_rows)
    # Lines start with margin numbers (same x as body pages) followed by
    # concordance text so pdftotext_rows / docling_rows produce >= 20 rows.
    # body_rows must drop all of them because they contain page:line refs.
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=11)
    pdf.text(72, 60, "INDEX")

    index_concordance = [
        "access 3:10 4:16",
        "advisement 3:21 barrier 3:12",
        "care 3:9 child 3:24",
        "condition 3:3 3:13",
        "cost 4:13 coverage 3:11",
        "delay 3:16 3:19",
        "diagnosis 3:6 3:10",
        "economic 4:9 experience 3:3",
        "families 3:4 3:20",
        "fatigue 4:5 4:6",
        "geographic 4:17 health 3:1",
        "insurance 3:11 journey 3:4",
        "options 4:2 4:3",
        "panel 4:23 priorities 3:12",
        "research 4:2 rural 4:18",
        "school 4:7 symptoms 3:5",
        "telehealth 4:19 testimony 3:12",
        "treatment 3:8 4:3",
        "work 4:8 years 3:5",
        "access 4:16 advisement 3:21",
        "barrier 4:17 care 3:9",
        "child 4:8 condition 3:13",
        "cost 4:14 coverage 4:11",
        "delay 3:19 diagnosis 3:6",
        "economic 4:10 experience 3:14",
    ]
    assert len(index_concordance) == 25

    y_pt = 90
    for i, concordance in enumerate(index_concordance):
        line_no = i + 1
        pdf.text(MARGIN_LEFT, y_pt, str(line_no))
        pdf.text(BODY_X, y_pt, concordance)
        y_pt += 24

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(output_path))
    print(f"Written: {output_path}")


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tests/fixtures/fixture.pdf")
    make_fixture_pdf(dest)
