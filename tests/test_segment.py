"""tests/test_segment.py -- unit tests for pipeline/segment.py.

All rows use synthetic text; no real transcript text appears here.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from pipeline.lines import Row
from pipeline.segment import (
    Turn,
    participant_turns,
    roles_record,
    segment,
    staff_surnames,
    strip_name_intro,
    write_roles,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

MID = "meeting-test"


def _rows(*items: tuple[int, int, str]) -> list[Row]:
    return [Row(page=p, line=ln, text=t) for p, ln, t in items]


# ---------------------------------------------------------------------------
# Titled label starts a turn
# ---------------------------------------------------------------------------


def test_titled_label_starts_turn():
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "MR. SMITH: Good morning."),
        (5, 3, "I have something to say."),
        (5, 4, "MS. JONES: Thank you."),
    )
    turns = segment(rows, MID)
    assert len(turns) == 2
    assert "Good morning." in turns[0].text
    assert "I have something to say." in turns[0].text
    assert "Thank you." in turns[1].text


# ---------------------------------------------------------------------------
# Caps label starts a turn
# ---------------------------------------------------------------------------


def test_caps_label_starts_turn():
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "ANDERSON: Hello everyone."),
        (5, 3, "More words here."),
        (5, 4, "CLARK: Thanks for sharing."),
    )
    turns = segment(rows, MID)
    assert len(turns) == 2
    assert "Hello everyone." in turns[0].text
    assert "More words here." in turns[0].text


# ---------------------------------------------------------------------------
# Q: row does NOT start a turn
# ---------------------------------------------------------------------------


def test_q_row_does_not_start_turn():
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "MR. BROWN: First speaker."),
        (5, 3, "Q: What is your name?"),
        (5, 4, "Still part of same turn."),
    )
    turns = segment(rows, MID)
    assert len(turns) == 1
    assert "Q: What is your name?" in turns[0].text


# ---------------------------------------------------------------------------
# A: row does NOT start a turn
# ---------------------------------------------------------------------------


def test_a_row_does_not_start_turn():
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "DR. KELLY: Begin."),
        (5, 3, "A: This is an answer."),
    )
    turns = segment(rows, MID)
    assert len(turns) == 1
    assert "A: This is an answer." in turns[0].text


# ---------------------------------------------------------------------------
# Staff detection via front matter
# ---------------------------------------------------------------------------


def test_staff_from_front_matter():
    """A speaker whose surname appears in front matter with FDA affiliation gets role=staff."""
    front = _rows(
        (2, 1, "PATRICIA WILSON"),
        (2, 2, "Food and Drug Administration"),
        (3, 1, "MARK DAVENPORT"),
        (3, 2, "Patient Advocacy Group"),
    )
    surnames = staff_surnames(front)
    assert "WILSON" in surnames
    assert "DAVENPORT" not in surnames


def test_segment_staff_role():
    """Segment assigns role=staff when surname is in staff_surnames."""
    rows = _rows(
        (2, 1, "PATRICIA WILSON"),
        (2, 2, "Food and Drug Administration"),
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "MS. WILSON: Welcome to the meeting."),
        (5, 3, "DR. GRANT: Thank you for joining us."),
    )
    turns = segment(rows, MID)
    staff = [t for t in turns if t.role == "staff"]
    assert len(staff) == 1
    assert "Welcome to the meeting." in staff[0].text


# ---------------------------------------------------------------------------
# Moderator detection (12+ turns)
# ---------------------------------------------------------------------------


def test_moderator_role_at_twelve_turns():
    """A speaker with exactly 12 turns gets role=moderator."""
    # MODERATORSMITH has 12 turns; SINGLEVOICE has only 1 turn (participant).
    rows = _rows((5, 1, "P R O C E E D I N G S"))
    for i in range(12):
        rows.append(Row(page=5 + i, line=2, text=f"MODERATORSMITH: Turn {i + 1}."))
    rows.append(Row(page=17, line=2, text="SINGLEVOICE: Just once."))

    turns = segment(rows, MID)
    mod_turns = [t for t in turns if t.role == "moderator"]
    assert len(mod_turns) == 12
    assert all("MODERATORSMITH" not in t.label_hash for t in turns)  # hash only
    participant_t = [t for t in turns if t.role == "participant"]
    assert len(participant_t) == 1


def test_moderator_role_below_twelve():
    """A speaker with 11 turns gets role=participant (not moderator)."""
    rows = _rows((5, 1, "P R O C E E D I N G S"))
    for i in range(11):
        rows.append(Row(page=5 + i, line=2, text=f"SPEAKERLONE: Turn {i + 1}."))

    turns = segment(rows, MID)
    assert all(t.role == "participant" for t in turns)


# ---------------------------------------------------------------------------
# Page and line spans across a page break
# ---------------------------------------------------------------------------


def test_turns_span_page_break():
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "MR. FORD: Starting here."),
        (5, 25, "Still the same turn end of page."),
        (6, 1, "Continuing on next page."),
        (6, 5, "MS. GRANT: New speaker here."),
    )
    turns = segment(rows, MID)
    assert len(turns) == 2
    # First turn starts page 5 and ends on page 6 (last row before next label)
    assert turns[0].page_start == 5
    assert turns[0].line_start == 2
    assert turns[0].page_end == 6
    assert turns[0].line_end == 1
    # Second turn
    assert turns[1].page_start == 6
    assert turns[1].line_start == 5


# ---------------------------------------------------------------------------
# No label string in roles_record or written JSON
# ---------------------------------------------------------------------------


def test_roles_record_no_label_strings():
    """No label string appears anywhere in json.dumps of roles_record."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "MR. SECRETNAME: Some testimony."),
        (5, 4, "ANOTHERVOICE: Reply here."),
    )
    turns = segment(rows, MID)
    record = roles_record(turns)
    dumped = json.dumps(record)
    assert "SECRETNAME" not in dumped
    assert "ANOTHERVOICE" not in dumped
    assert "MR." not in dumped
    # Keys should be 16-char hex strings
    for key in record:
        assert re.fullmatch(r"[0-9a-f]{16}", key), f"Non-hex key: {key}"


def test_write_roles_no_label_strings(tmp_path):
    """Written data/roles/<meeting_id>.json must not contain any label strings."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "DR. HIDDENNAME: Sharing experience."),
        (5, 4, "CAPSVOICE: Another comment."),
    )
    turns = segment(rows, MID)
    write_roles(MID, turns, tmp_path)
    written = (tmp_path / "roles" / f"{MID}.json").read_text()
    assert "HIDDENNAME" not in written
    assert "CAPSVOICE" not in written
    assert "DR." not in written
    # Verify it is valid JSON with hex keys
    data = json.loads(written)
    for key in data:
        assert re.fullmatch(r"[0-9a-f]{16}", key), f"Non-hex key: {key}"


# ---------------------------------------------------------------------------
# participant_turns filter
# ---------------------------------------------------------------------------


def test_participant_turns_excludes_staff_and_moderator():
    rows = _rows(
        (2, 1, "DIANA BROOKS"),
        (2, 2, "FDA"),
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "MS. BROOKS: Staff welcome."),
    )
    for i in range(12):
        rows.append(Row(page=6 + i, line=1, text=f"MODERATORGUY: Turn {i + 1}."))

    rows.append(Row(page=20, line=1, text="PARTICIPANT: My story."))

    turns = segment(rows, MID)
    p_turns = participant_turns(turns)
    assert all(t.role == "participant" for t in p_turns)
    # At least the PARTICIPANT turn is included
    assert any("My story." in t.text for t in p_turns)


# ---------------------------------------------------------------------------
# strip_name_intro
# ---------------------------------------------------------------------------


def test_strip_name_intro_basic():
    result = strip_name_intro("Hi, my name is Jane Q Roe and I have lupus.")
    assert "Jane" not in result
    assert "and I have lupus." in result
    assert "my name is [name withheld]" in result


def test_strip_name_intro_no_match():
    text = "I want to talk about my condition."
    assert strip_name_intro(text) == text


def test_strip_name_intro_case_insensitive():
    result = strip_name_intro("MY NAME IS Bob Smith today.")
    assert "Bob" not in result
    assert "my name is [name withheld]" in result.lower()


def test_strip_name_intro_single_name():
    result = strip_name_intro("My name is Alice and I am here.")
    assert "Alice" not in result
    assert "my name is [name withheld]" in result.lower()
