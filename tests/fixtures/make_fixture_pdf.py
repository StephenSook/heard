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


def _pt_to_mm(pt: float) -> float:
    return pt * 25.4 / 72.0


def make_fixture_pdf(output_path: Path) -> None:
    pdf = FPDF(unit="pt", format="letter")
    pdf.set_auto_page_break(False)

    # -------------------------------------------------------------------
    # Page 1: cover page (no line numbers)
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=14)
    pdf.set_xy(_pt_to_mm(180), _pt_to_mm(300))
    pdf.cell(0, _pt_to_mm(20), "ADVISORY COMMITTEE MEETING", ln=True)
    pdf.set_xy(_pt_to_mm(220), _pt_to_mm(330))
    pdf.cell(0, _pt_to_mm(20), "Patient-Focused Drug Development", ln=True)
    pdf.set_xy(_pt_to_mm(260), _pt_to_mm(360))
    pdf.cell(0, _pt_to_mm(20), "Synthetic Condition Study Day", ln=True)

    # -------------------------------------------------------------------
    # Page 2: PROCEEDINGS header page (no body lines)
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=14)
    # Spaced-out "P R O C E E D I N G S" so body_rows can detect it.
    pdf.set_xy(_pt_to_mm(180), _pt_to_mm(380))
    pdf.cell(0, _pt_to_mm(20), "P R O C E E D I N G S", ln=True)

    # -------------------------------------------------------------------
    # Page 3: body page -- ONE space between number and text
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

        # Line number at MARGIN_LEFT.
        pdf.set_xy(_pt_to_mm(MARGIN_LEFT), _pt_to_mm(y_pt))
        pdf.set_font("Courier", size=11)
        pdf.cell(_pt_to_mm(BODY_X - MARGIN_LEFT), _pt_to_mm(line_height_pt),
                 str(line_no), ln=False)

        # Body text at BODY_X (one space gap -- achieved by tight cell widths).
        pdf.set_xy(_pt_to_mm(BODY_X), _pt_to_mm(y_pt))
        pdf.cell(0, _pt_to_mm(line_height_pt), text, ln=False)

    # -------------------------------------------------------------------
    # Page 4: body page -- multiple spaces (wider gap) between number and text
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

    # Use a larger gap (extra spaces) between number and text on this page.
    for i, text in enumerate(body_lines_p4):
        line_no = i + 1
        y_pt = start_y + i * line_height_pt

        # Line number at MARGIN_LEFT -- same position.
        pdf.set_xy(_pt_to_mm(MARGIN_LEFT), _pt_to_mm(y_pt))
        pdf.set_font("Courier", size=11)
        # Wider cell creates more visual space between number and body.
        num_cell_w = BODY_X - MARGIN_LEFT + 18  # extra 18 pt gap
        pdf.cell(_pt_to_mm(num_cell_w), _pt_to_mm(line_height_pt),
                 str(line_no), ln=False)

        # Body text starts a bit further right (one extra column = 18 pt).
        body_x2 = BODY_X + 18
        pdf.set_xy(_pt_to_mm(body_x2), _pt_to_mm(y_pt))
        pdf.cell(0, _pt_to_mm(line_height_pt), text, ln=False)

    # -------------------------------------------------------------------
    # Page 5: word index (back-of-book; should be dropped by body_rows)
    # -------------------------------------------------------------------
    pdf.add_page()
    pdf.set_font("Courier", size=11)
    pdf.set_xy(_pt_to_mm(72), _pt_to_mm(60))
    pdf.cell(0, _pt_to_mm(20), "INDEX", ln=True)

    index_entries = [
        "access 3:10 4:16",
        "advisement 3:21",
        "barrier 3:12 3:17",
        "care 3:9",
        "child 3:24 4:8",
        "condition 3:3 3:13",
        "cost 4:13",
        "coverage 3:11",
        "delay 3:16 3:19",
        "diagnosis 3:6 3:10",
        "economic 4:9",
        "experience 3:3 3:14",
        "families 3:4 3:20",
        "fatigue 4:5 4:6",
        "geographic 4:17",
        "health 3:1 4:11",
        "insurance 3:11",
        "journey 3:4",
        "options 4:2 4:3",
        "panel 4:23",
        "priorities 3:12",
        "research 4:2",
        "rural 4:18",
        "school 4:7",
        "symptoms 3:5",
        "telehealth 4:19",
        "testimony 3:12 4:22",
        "treatment 3:8 4:3",
        "work 4:8",
        "years 3:5 3:6",
    ]

    y_pt = 90
    for entry in index_entries:
        pdf.set_xy(_pt_to_mm(72), _pt_to_mm(y_pt))
        pdf.cell(0, _pt_to_mm(16), entry, ln=False)
        y_pt += 16

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(output_path))
    print(f"Written: {output_path}")


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tests/fixtures/fixture.pdf")
    make_fixture_pdf(dest)
