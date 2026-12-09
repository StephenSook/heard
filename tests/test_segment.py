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
    _load_overrides,
    _make_label_hash,
    participant_turns,
    role_counts,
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


# ---------------------------------------------------------------------------
# Mixed-case roster name + title row + "CDER, FDA" row -> staff
# ---------------------------------------------------------------------------


def test_mixed_case_name_with_title_and_cder_fda():
    """Mixed-case 'First Last, MD' followed by a 'CDER, FDA' row is staff."""
    front = _rows(
        (1, 1, "Patricia Wilson, MD"),
        (1, 2, "Reviewer"),
        (1, 3, "CDER, FDA"),
        (1, 4, "Mark Davenport"),
        (1, 5, "Patient Group"),
    )
    surnames = staff_surnames(front)
    assert "WILSON" in surnames
    assert "DAVENPORT" not in surnames


# ---------------------------------------------------------------------------
# "FIRST LAST, FDA, CDER" on one line -> staff
# ---------------------------------------------------------------------------


def test_name_with_fda_cder_on_one_line():
    """'First Last, FDA, CDER' on a single line is staff."""
    front = _rows(
        (1, 1, "Janet Rivera, FDA, CDER"),
        (1, 2, "Robert Green"),
        (1, 3, "Some Other Affiliation"),
    )
    surnames = staff_surnames(front)
    assert "RIVERA" in surnames
    assert "GREEN" not in surnames


# ---------------------------------------------------------------------------
# FDA REPRESENTATIVES: header -> names inside are staff until PANELISTS:
# ---------------------------------------------------------------------------


def test_fda_representatives_header_section():
    """Names under 'FDA REPRESENTATIVES:' header are staff; stops at 'PANELISTS:'."""
    front = _rows(
        (1, 1, "FDA REPRESENTATIVES:"),
        (1, 2, "Alice Nguyen"),
        (1, 3, "Bob Chen"),
        (1, 4, "PANELISTS:"),
        (1, 5, "Carol Osei"),
    )
    surnames = staff_surnames(front)
    assert "NGUYEN" in surnames
    assert "CHEN" in surnames
    assert "OSEI" not in surnames


# ---------------------------------------------------------------------------
# Participant listed just BEFORE an FDA STAFF header is NOT staff
# ---------------------------------------------------------------------------


def test_participant_before_fda_staff_header_not_staff():
    """A name appearing before an 'FDA STAFF' header is not automatically staff."""
    front = _rows(
        (1, 1, "Carol Osei"),
        (1, 2, "Patient Community"),
        (1, 3, "FDA STAFF"),
        (1, 4, "David Park"),
    )
    surnames = staff_surnames(front)
    assert "OSEI" not in surnames
    assert "PARK" in surnames


# ---------------------------------------------------------------------------
# Self-introduction: body turn with title + FDA affiliation -> staff
# ---------------------------------------------------------------------------


def test_self_intro_title_fda_is_staff():
    """'My name is Pat Example and I am the Associate Director in the Division
    of Example Products' makes that speaker staff."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "STAFFPERSON: My name is Pat Example and I am the Associate "
               "Director in the Division of Example Products at CDER."),
        (5, 3, "PARTICIPANT: I live with this condition every day."),
    )
    turns = segment(rows, MID)
    staff_t = [t for t in turns if t.role == "staff"]
    participant_t = [t for t in turns if t.role == "participant"]
    assert len(staff_t) == 1
    assert len(participant_t) == 1


# ---------------------------------------------------------------------------
# Gratitude mention of FDA does NOT make a patient turn staff
# ---------------------------------------------------------------------------


def test_grateful_to_fda_stays_participant():
    """'I'm so grateful to the FDA for listening' stays participant."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "PATIENTVOICE: I'm so grateful to the FDA for listening to us."),
    )
    turns = segment(rows, MID)
    assert len(turns) == 1
    assert turns[0].role == "participant"


# ---------------------------------------------------------------------------
# OPERATOR and UNIDENTIFIED FEMALE SPEAKER get role "other"
# ---------------------------------------------------------------------------


def test_operator_gets_role_other():
    """OPERATOR label gets role='other' and is excluded from participant_turns."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "OPERATOR: Please state your name."),
        (5, 3, "UNIDENTIFIED FEMALE SPEAKER: Hello."),
        (5, 4, "REGULARVOICE: My comment."),
    )
    turns = segment(rows, MID)
    other_t = [t for t in turns if t.role == "other"]
    assert len(other_t) == 2
    p_turns = participant_turns(turns)
    assert all(t.role == "participant" for t in p_turns)
    # OPERATOR and UNIDENTIFIED not in participant_turns
    assert not any("Please state" in t.text for t in p_turns)
    assert not any("Hello." in t.text for t in p_turns)


# ---------------------------------------------------------------------------
# role_counts returns distinct speakers per role
# ---------------------------------------------------------------------------


def test_role_counts_distinct_speakers():
    """role_counts returns the number of distinct label_hash values per role."""
    rows = _rows(
        (2, 1, "Alice Wang"),
        (2, 2, "CDER"),
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "WANG: Staff remark one."),
        (5, 3, "WANG: Staff remark two."),
        (5, 4, "OPERATOR: Please hold."),
        (5, 5, "SPEAKERALPHA: My experience."),
        (5, 6, "SPEAKERBETA: Another story."),
    )
    turns = segment(rows, MID)
    counts = role_counts(turns)
    # WANG has 2 turns but is 1 distinct speaker
    assert counts.get("staff", 0) == 1
    # OPERATOR is 1 distinct "other" speaker
    assert counts.get("other", 0) == 1
    # Two distinct participant speakers
    assert counts.get("participant", 0) == 2


# ---------------------------------------------------------------------------
# Curly-apostrophe in self-intro -> staff
# ---------------------------------------------------------------------------


def test_curly_apostrophe_director_is_staff():
    """'I\u2019m the director of the Division of ...' (curly apostrophe) is staff."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "STAFFPERSON: Good morning. I\u2019m Pat Example, the director of "
               "the Division of Example Products at CDER."),
        (5, 3, "PARTICIPANT: I live with this condition every day."),
    )
    turns = segment(rows, MID)
    staff_t = [t for t in turns if t.role == "staff"]
    assert len(staff_t) == 1
    # Turn.text must still hold the original curly apostrophe
    assert "\u2019" in staff_t[0].text


def test_self_intro_at_cder_is_staff():
    """'My name is Pat Example and I'm at the Center for Drug Evaluation and
    Research' makes the speaker staff."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "STAFFPERSON: My name is Pat Example and I'm at the Center for Drug "
               "Evaluation and Research."),
        (5, 3, "PARTICIPANT: I live with this condition every day."),
    )
    turns = segment(rows, MID)
    staff_t = [t for t in turns if t.role == "staff"]
    assert len(staff_t) == 1


# ---------------------------------------------------------------------------
# Presenter role
# ---------------------------------------------------------------------------


def test_next_slide_is_presenter():
    """A speaker who says 'Next slide, please.' becomes presenter."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "PRESENTER: Next slide, please."),
        (5, 3, "PARTICIPANT: I live with pain every day."),
    )
    turns = segment(rows, MID)
    presenter_t = [t for t in turns if t.role == "presenter"]
    assert len(presenter_t) == 1
    # Presenter is excluded from participant_turns
    p_turns = participant_turns(turns)
    assert all(t.role == "participant" for t in p_turns)
    assert not any("Next slide" in t.text for t in p_turns)


def test_disclosures_is_presenter():
    """A speaker who says 'my disclosures are listed here' becomes presenter."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "DISCLOSEPERSON: Thank you. My disclosures are listed here."),
        (5, 3, "PARTICIPANT: I have been living with this for ten years."),
    )
    turns = segment(rows, MID)
    presenter_t = [t for t in turns if t.role == "presenter"]
    assert len(presenter_t) == 1
    p_turns = participant_turns(turns)
    assert not any("disclosures" in t.text.lower() for t in p_turns)


def test_slide_at_park_stays_participant():
    """'he likes to slide down the slide at the park' does NOT match presenter."""
    rows = _rows(
        (5, 1, "P R O C E E D I N G S"),
        (5, 2, "PATIENT: My son is seven and he likes to slide down the slide "
               "at the park despite his diagnosis."),
    )
    turns = segment(rows, MID)
    assert turns[0].role == "participant"


# ---------------------------------------------------------------------------
# Role overrides
# ---------------------------------------------------------------------------


def _make_12turn_rows(meeting_id: str, label: str) -> list[Row]:
    """Return rows giving 'label' exactly 12 turns (would be moderator without override)."""
    rows = [Row(page=5, line=1, text="P R O C E E D I N G S")]
    for i in range(12):
        rows.append(Row(page=5 + i, line=2, text=f"{label}: Turn {i + 1}."))
    return rows


def test_override_turns_moderator_into_participant(tmp_path):
    """An override for a 12-turn speaker makes all their turns 'participant'."""
    label = "OVERRIDEVOICE"
    lhash = _make_label_hash("TESTMTG", label)
    override_file = tmp_path / "role_overrides.json"
    override_file.write_text(
        f'{{"TESTMTG": {{"{lhash}": {{"role": "participant", "why": "test override"}}}}}}'
    )
    overrides = _load_overrides(override_file)
    assert overrides == {"TESTMTG": {lhash: "participant"}}

    # Patch module-level dict for this call only.
    import pipeline.segment as _seg
    original = _seg._ROLE_OVERRIDES
    _seg._ROLE_OVERRIDES = overrides
    try:
        rows = _make_12turn_rows("TESTMTG", label)
        turns = segment(rows, "TESTMTG")
        assert all(t.role == "participant" for t in turns)
    finally:
        _seg._ROLE_OVERRIDES = original


def test_override_does_not_affect_other_meeting():
    """The same label_hash in a different meeting is not overridden."""
    label = "OVERRIDEVOICE"
    lhash = _make_label_hash("TESTMTG", label)

    import pipeline.segment as _seg
    original = _seg._ROLE_OVERRIDES
    _seg._ROLE_OVERRIDES = {"TESTMTG": {lhash: "participant"}}
    try:
        # Same label string in a DIFFERENT meeting produces a different hash,
        # so the override does not apply.
        rows = _make_12turn_rows("OTHERMTG", label)
        turns = segment(rows, "OTHERMTG")
        assert all(t.role == "moderator" for t in turns)
    finally:
        _seg._ROLE_OVERRIDES = original


def test_non_participant_override_raises(tmp_path):
    """An override with role != 'participant' raises ValueError at load time."""
    override_file = tmp_path / "role_overrides.json"
    override_file.write_text(
        '{"MX": {"abcd1234abcd1234": {"role": "staff", "why": "test"}}}'
    )
    with pytest.raises(ValueError, match="only 'participant' is allowed"):
        _load_overrides(override_file)


def test_committed_overrides_keys_are_hex_and_why_is_ascii():
    """Every key in data/role_overrides.json is 16 lowercase hex chars and every 'why' is ASCII."""
    overrides_path = Path(__file__).parent.parent / "data" / "role_overrides.json"
    if not overrides_path.exists():
        pytest.skip("data/role_overrides.json not present")
    raw = json.loads(overrides_path.read_text())
    for meeting_id, entries in raw.items():
        for lhash, spec in entries.items():
            assert re.fullmatch(r"[0-9a-f]{16}", lhash), (
                f"{meeting_id}: key {lhash!r} is not 16 lowercase hex chars"
            )
            why = spec.get("why", "")
            assert why.isascii(), (
                f"{meeting_id}/{lhash}: 'why' contains non-ASCII characters"
            )
