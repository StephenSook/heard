"""pipeline/segment.py -- split transcript rows into speaker turns.

Keeps speaker labels out of git: only label_hash is stored in data/.
label_hash = sha256(f"{meeting_id}|{label}") hex, first 16 chars,
where label is upper-cased with spaces collapsed.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from pipeline.lines import Row

# ---------------------------------------------------------------------------
# Speaker label patterns
# ---------------------------------------------------------------------------

_TITLED_RE = re.compile(
    r"^(MR|MS|MRS|DR|MISS|MX)\.\s+"
    r"([A-Z][A-Za-z'\-]+(?:[ \-][A-Z][A-Za-z'\-]+){0,2}):\s*(.*)$"
)

_CAPS_SKIP = {"Q", "A", "NOTE", "AGENDA", "CONTENTS", "P R O C E E D I N G S"}

_CAPS_RE = re.compile(
    r"^([A-Z][A-Z'\-\.]+(?: [A-Z][A-Z'\-\.]+){0,3}):\s*(.*)$"
)

# ---------------------------------------------------------------------------
# Titles to strip when extracting surnames
# ---------------------------------------------------------------------------

_STRIP_TITLES = {"DR", "MR", "MS", "MRS", "MD", "PHD", "RN", "JR", "SR", "II", "III"}

# ---------------------------------------------------------------------------
# Government affiliation pattern
# ---------------------------------------------------------------------------

_GOV_RE = re.compile(
    r"Food and Drug|FDA\b|Health and Human|Centers for Disease"
    r"|National Institutes|Public Health Service|CDER|CBER|CDRH|Office of New Drugs",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Turn:
    meeting_id: str
    label_hash: str
    role: str
    page_start: int
    line_start: int
    page_end: int
    line_end: int
    text: str


# ---------------------------------------------------------------------------
# label_hash
# ---------------------------------------------------------------------------


def _make_label_hash(meeting_id: str, label: str) -> str:
    """sha256('{meeting_id}|{label}') hex, first 16 chars.

    label is upper-cased with spaces collapsed before hashing.
    """
    normalised = " ".join(label.upper().split())
    digest = hashlib.sha256(f"{meeting_id}|{normalised}".encode()).hexdigest()
    return digest[:16]


# ---------------------------------------------------------------------------
# Parse a row for a speaker label
# ---------------------------------------------------------------------------


def _parse_label(text: str) -> tuple[str, str] | None:
    """Return (label, remainder) if text starts a speaker turn, else None."""
    m = _TITLED_RE.match(text)
    if m:
        label = f"{m.group(1)}. {m.group(2)}"
        return label, m.group(3)
    m = _CAPS_RE.match(text)
    if m:
        label = m.group(1)
        if label in _CAPS_SKIP:
            return None
        return label, m.group(2)
    return None


# ---------------------------------------------------------------------------
# staff_surnames
# ---------------------------------------------------------------------------


def staff_surnames(front_rows: list[Row]) -> set[str]:
    """Return surnames of staff members identified in the front matter.

    A name line (all-caps, 2-5 words before any comma) followed within 8
    rows by a government affiliation adds the name's surname to the set.
    Surname = last word after removing known title tokens.
    """
    _NAME_RE = re.compile(r"^([A-Z][A-Z\s\-\.]+)(?:,|$)")

    surnames: set[str] = set()

    for i, row in enumerate(front_rows):
        m = _NAME_RE.match(row.text)
        if not m:
            continue
        words = m.group(1).split()
        if not (2 <= len(words) <= 5):
            continue
        # Look ahead up to 8 rows for a government affiliation.
        window = front_rows[i + 1 : i + 9]
        if not any(_GOV_RE.search(r.text) for r in window):
            continue
        # Extract surname: last word after stripping titles.
        filtered = [w for w in words if w.rstrip(".") not in _STRIP_TITLES]
        if not filtered:
            continue
        surnames.add(filtered[-1])

    return surnames


# ---------------------------------------------------------------------------
# segment
# ---------------------------------------------------------------------------


def segment(rows: list[Row], meeting_id: str) -> list[Turn]:
    """Split rows into speaker turns.

    role priority: staff > moderator (12+ turns) > participant.
    """
    from pipeline.lines import body_rows as _body_rows

    b_rows = _body_rows(rows)
    # Front rows = everything before body
    start_body = rows.index(b_rows[0]) if b_rows else len(rows)
    front = rows[:start_body]
    _surnames = staff_surnames(front)

    # Pass 1: collect raw turns (label_hash, page/line, text lines)
    raw: list[tuple[str, str, int, int, list[str], int, int]] = []
    # (label, label_hash, page_start, line_start, text_parts, page_end, line_end)

    current_label: str | None = None
    current_hash: str | None = None
    current_page_start = 0
    current_line_start = 0
    current_parts: list[str] = []
    current_page_end = 0
    current_line_end = 0

    for row in b_rows:
        parsed = _parse_label(row.text)
        if parsed is not None:
            if current_label is not None:
                raw.append((
                    current_label, current_hash,
                    current_page_start, current_line_start,
                    current_parts,
                    current_page_end, current_line_end,
                ))
            current_label, remainder = parsed
            current_hash = _make_label_hash(meeting_id, current_label)
            current_page_start = row.page
            current_line_start = row.line
            current_page_end = row.page
            current_line_end = row.line
            current_parts = [remainder] if remainder else []
        else:
            if current_label is not None:
                current_parts.append(row.text)
                current_page_end = row.page
                current_line_end = row.line

    if current_label is not None:
        raw.append((
            current_label, current_hash,
            current_page_start, current_line_start,
            current_parts,
            current_page_end, current_line_end,
        ))

    # Count turns per hash to detect moderators.
    from collections import Counter
    turn_counts: Counter[str] = Counter(r[1] for r in raw)

    # Pass 2: assign roles.
    turns: list[Turn] = []
    for label, lhash, ps, ls, parts, pe, le in raw:
        # Extract surname from label for staff check.
        surname = _surname_from_label(label)
        if surname and surname in _surnames:
            role = "staff"
        elif turn_counts[lhash] >= 12:
            role = "moderator"
        else:
            role = "participant"
        text = " ".join(parts)
        turns.append(Turn(
            meeting_id=meeting_id,
            label_hash=lhash,
            role=role,
            page_start=ps,
            line_start=ls,
            page_end=pe,
            line_end=le,
            text=text,
        ))

    return turns


def _surname_from_label(label: str) -> str | None:
    """Extract surname from a speaker label string."""
    # Remove titled prefix (MR. / MS. etc.)
    label_clean = re.sub(r"^(?:MR|MS|MRS|DR|MISS|MX)\.\s+", "", label)
    words = label_clean.split()
    filtered = [w for w in words if w.rstrip(".") not in _STRIP_TITLES]
    return filtered[-1] if filtered else None


# ---------------------------------------------------------------------------
# participant_turns / strip_name_intro
# ---------------------------------------------------------------------------


def participant_turns(turns: list[Turn]) -> list[Turn]:
    """Return only turns with role 'participant'."""
    return [t for t in turns if t.role == "participant"]


# Match "my name is" case-insensitively, then one to four Capitalised words.
# The name group uses explicit [A-Z] (not (?i)) to stay case-sensitive.
_NAME_INTRO_RE = re.compile(
    r"(?i:my name is)\s+([A-Z][a-z]*(?:\s+[A-Z][a-z]*){0,3})\b"
)


def strip_name_intro(text: str) -> str:
    """Replace 'my name is <Name>' with 'my name is [name withheld]'."""
    return _NAME_INTRO_RE.sub("my name is [name withheld]", text)


# ---------------------------------------------------------------------------
# roles_record / write_roles
# ---------------------------------------------------------------------------


def roles_record(turns: list[Turn]) -> dict[str, str]:
    """Return {label_hash: role} -- no label strings."""
    return {t.label_hash: t.role for t in turns}


def write_roles(meeting_id: str, turns: list[Turn], out_dir: Path) -> None:
    """Write data/roles/<meeting_id>.json with sorted keys."""
    roles_dir = out_dir / "roles"
    roles_dir.mkdir(parents=True, exist_ok=True)
    record = roles_record(turns)
    path = roles_dir / f"{meeting_id}.json"
    path.write_text(json.dumps(dict(sorted(record.items())), indent=2) + "\n")
