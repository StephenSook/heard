"""pipeline/segment.py -- split transcript rows into speaker turns.

Keeps speaker labels out of git: only label_hash is stored in data/.
label_hash = sha256(f"{meeting_id}|{label}") hex, first 16 chars,
where label is upper-cased with spaces collapsed.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pipeline.lines import Row

# ---------------------------------------------------------------------------
# Role overrides (data/role_overrides.json)
# Keyed by meeting_id -> label_hash -> {role, why}.
# A missing file means no overrides. Only "participant" is allowed as role.
# ---------------------------------------------------------------------------

_OVERRIDES_PATH = Path(__file__).parent.parent / "data" / "role_overrides.json"


def _load_overrides(path: Path) -> dict[str, dict[str, str]]:
    """Load and validate the role overrides file.

    Returns {meeting_id: {label_hash: role}} -- the 'why' field is consumed
    here for validation only.

    Raises ValueError if any override role is not 'participant', if any key
    is not a 16-character lowercase hex string, or if any 'why' value
    contains non-ASCII characters.
    """
    if not path.exists():
        return {}
    raw: dict = json.loads(path.read_text())
    result: dict[str, dict[str, str]] = {}
    for meeting_id, entries in raw.items():
        result[meeting_id] = {}
        for lhash, spec in entries.items():
            if not re.fullmatch(r"[0-9a-f]{16}", lhash):
                raise ValueError(
                    f"role_overrides: key {lhash!r} is not 16 lowercase hex chars"
                )
            role = spec["role"]
            if role != "participant":
                raise ValueError(
                    f"role_overrides: only 'participant' is allowed; got {role!r}"
                )
            why = spec.get("why", "")
            if not why.isascii():
                raise ValueError(
                    f"role_overrides: 'why' for {lhash} contains non-ASCII characters"
                )
            result[meeting_id][lhash] = role
    return result


_ROLE_OVERRIDES: dict[str, dict[str, str]] = _load_overrides(_OVERRIDES_PATH)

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
# Titles / credentials to strip when extracting surnames
# ---------------------------------------------------------------------------

_STRIP_TITLES = {
    "DR", "MR", "MS", "MRS", "MD", "PHD", "RN", "MPH", "PHARMD",
    "JR", "SR", "II", "III",
}

# ---------------------------------------------------------------------------
# Government affiliation pattern
# ---------------------------------------------------------------------------

_GOV_RE = re.compile(
    r"Food and Drug|FDA\b|Health and Human|Centers for Disease"
    r"|National Institutes|Public Health Service|CDER|CBER|CDRH|Office of New Drugs",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Name line pattern for front matter (mixed-case, 2-5 words)
# ---------------------------------------------------------------------------

_NAME_LINE_RE = re.compile(
    r"^([A-Z][A-Za-z'\-\.]*(?:\s+[A-Z][A-Za-z'\-\.]*){1,4})"
    r"(?:,\s*(.*))?$"
)

# ---------------------------------------------------------------------------
# Staff-section header / terminator patterns
# ---------------------------------------------------------------------------

_STAFF_HEADER_RE = re.compile(
    r"\bFDA\b.*\b(STAFF|REPRESENTATIVES|PANEL|PANELISTS|SPEAKERS)\b"
    r"|\bSTAFF PRESENTATIONS\b",
    re.IGNORECASE,
)

_STAFF_SECTION_END_RE = re.compile(
    r"\b(PARTICIPANTS?|PANELISTS?|PANEL|PATIENTS?|PUBLIC|EXTERNAL|AGENDA|CONTENTS|PROCEEDINGS)\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Self-introduction staff detection patterns (body turns)
# ---------------------------------------------------------------------------

_SELF_INTRO_TITLE_RE = re.compile(
    r"\b(?:[Mm]y name is|I am|I'm)\b[^.?!]{0,160}?"
    r"\b(?:[Dd]irector|[Dd]eputy|[Oo]fficer|[Rr]eviewer|[Tt]eam [Ll]eader|"
    r"[Cc]hief|[Ss]cientist|[Aa]nalyst|[Mm]anager|[Cc]ommissioner|"
    r"[Cc]oordinator)\b[^.?!]{0,120}?"
    r"\b(?:FDA|Food and Drug Administration|CDER|CBER|CDRH|"
    r"Center for Drug|Center for Biologics|Office of|Division of)\b"
)

_SELF_INTRO_WORK_RE = re.compile(
    r"\bI work (?:at|for|in) (?:the )?(?:FDA|Food and Drug Administration)\b"
)

_SELF_INTRO_AT_RE = re.compile(
    r"\b(?:I am|I'm) (?:at|with|from|in) (?:the )?(?:Center for Drug|Center for Biologics|CDER|CBER|Office of|Division of)\b"
)

# ---------------------------------------------------------------------------
# Presenter slide / disclosure patterns
# ---------------------------------------------------------------------------

_PRESENTER_RE = re.compile(
    r"\b(?:next|this|that|following|previous|last|my) slides?\b"
    r"|\bon the slide\b"
    r"|\b(?:my disclosures|conflicts? of interest|consulting relationship|no financial relationships?)\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# OPERATOR / UNIDENTIFIED label patterns
# ---------------------------------------------------------------------------

_OTHER_LABEL_RE = re.compile(
    r"^(?:OPERATOR|CALL OPERATOR|UNIDENTIFIED\b)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Curly-quote normalisation (applied to a copy before pattern matching)
# ---------------------------------------------------------------------------


def _normalise_quotes(text: str) -> str:
    """Return a copy of text with curly quotes replaced by ASCII equivalents."""
    return (
        text
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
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

    Rules applied in order for each name line:
      (a) its inline tail matches a government affiliation pattern;
      (b) one of the next 4 rows matches the government pattern, stopping
          early at the next name line;
      (c) the row sits inside a staff section (started by an FDA STAFF /
          FDA REPRESENTATIVES / etc. header, ended by PANELISTS / PATIENT /
          etc. header).
    """
    surnames: set[str] = set()

    # Determine which rows are inside a staff section.
    in_staff_section: list[bool] = [False] * len(front_rows)
    active = False
    for idx, row in enumerate(front_rows):
        text = row.text.strip()
        if _STAFF_HEADER_RE.search(text):
            active = True
            in_staff_section[idx] = False  # header itself is not a name row
            continue
        if active and _STAFF_SECTION_END_RE.search(text) and not _STAFF_HEADER_RE.search(text):
            active = False
        in_staff_section[idx] = active

    for i, row in enumerate(front_rows):
        # Strip trailing "(ph)" (phonetic spelling indicator)
        text = row.text.strip()
        text_clean = re.sub(r"\s*\(ph\)\s*$", "", text, flags=re.IGNORECASE)

        m = _NAME_LINE_RE.match(text_clean)
        if not m:
            continue
        name_part = m.group(1)
        tail = m.group(2) or ""
        words = name_part.split()
        if not (2 <= len(words) <= 5):
            continue

        # (a) Tail on the same line contains government affiliation.
        is_staff = bool(tail and _GOV_RE.search(tail))

        # (b) Look ahead up to 4 rows, stop at next name line.
        if not is_staff:
            for j in range(i + 1, min(i + 5, len(front_rows))):
                next_text = front_rows[j].text.strip()
                next_clean = re.sub(r"\s*\(ph\)\s*$", "", next_text, flags=re.IGNORECASE)
                if _NAME_LINE_RE.match(next_clean) and next_clean != text_clean:
                    break
                if _GOV_RE.search(next_text):
                    is_staff = True
                    break

        # (c) Row sits inside a staff section.
        if not is_staff and in_staff_section[i]:
            is_staff = True

        if not is_staff:
            continue

        # Surname = last word after removing titles/credentials, upper-cased.
        words_upper = [w.upper().rstrip(".") for w in words]
        filtered = [w for w in words_upper if w not in _STRIP_TITLES]
        if not filtered:
            continue
        surnames.add(filtered[-1])

    return surnames


# ---------------------------------------------------------------------------
# _surname_from_label
# ---------------------------------------------------------------------------


def _surname_from_label(label: str) -> str | None:
    """Extract surname from a speaker label string."""
    # Remove titled prefix (MR. / MS. etc.)
    label_clean = re.sub(r"^(?:MR|MS|MRS|DR|MISS|MX)\.\s+", "", label)
    words = label_clean.upper().split()
    filtered = [w.rstrip(".") for w in words if w.rstrip(".") not in _STRIP_TITLES]
    return filtered[-1] if filtered else None


# ---------------------------------------------------------------------------
# _is_other_label
# ---------------------------------------------------------------------------


def _is_other_label(label: str) -> bool:
    """Return True for OPERATOR, CALL OPERATOR, or UNIDENTIFIED... labels."""
    return bool(_OTHER_LABEL_RE.match(label))


# ---------------------------------------------------------------------------
# segment
# ---------------------------------------------------------------------------


def segment(rows: list[Row], meeting_id: str) -> list[Turn]:
    """Split rows into speaker turns.

    role priority: other > staff (roster + self-intro) > presenter > moderator (12+ turns)
    > participant.
    """
    from pipeline.lines import body_rows as _body_rows

    b_rows = _body_rows(rows)
    # Front rows = everything before body
    start_body = rows.index(b_rows[0]) if b_rows else len(rows)
    front = rows[:start_body]
    _surnames = staff_surnames(front)

    # Pass 1: collect raw turns (label, label_hash, page/line, text lines)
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
    turn_counts: Counter[str] = Counter(r[1] for r in raw)

    # Collect all turn texts per hash for self-intro check.
    texts_by_hash: dict[str, list[str]] = {}
    for label, lhash, _ps, _ls, parts, _pe, _le in raw:
        texts_by_hash.setdefault(lhash, []).append(" ".join(parts))

    # Determine which hashes are staff via self-introduction.
    staff_by_intro: set[str] = set()
    for lhash, turn_texts in texts_by_hash.items():
        for txt in turn_texts:
            snippet = _normalise_quotes(txt[:400])
            if (
                _SELF_INTRO_TITLE_RE.search(snippet)
                or _SELF_INTRO_WORK_RE.search(snippet)
                or _SELF_INTRO_AT_RE.search(snippet)
            ):
                staff_by_intro.add(lhash)
                break

    # Determine which hashes are presenters (slide talks / disclosures).
    presenter_hashes: set[str] = set()
    for lhash, turn_texts in texts_by_hash.items():
        for txt in turn_texts:
            if _PRESENTER_RE.search(_normalise_quotes(txt)):
                presenter_hashes.add(lhash)
                break

    # Pass 2: assign roles.
    meeting_overrides = _ROLE_OVERRIDES.get(meeting_id, {})
    turns: list[Turn] = []
    for label, lhash, ps, ls, parts, pe, le in raw:
        if _is_other_label(label):
            role = "other"
        else:
            surname = _surname_from_label(label)
            if (surname and surname in _surnames) or lhash in staff_by_intro:
                role = "staff"
            elif lhash in presenter_hashes:
                role = "presenter"
            elif turn_counts[lhash] >= 12:
                role = "moderator"
            else:
                role = "participant"
            # Apply committed override after pass 2 (only "participant" allowed).
            if lhash in meeting_overrides:
                role = meeting_overrides[lhash]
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


# ---------------------------------------------------------------------------
# role_counts
# ---------------------------------------------------------------------------


def role_counts(turns: list[Turn]) -> dict[str, int]:
    """Return number of distinct speakers (label_hash) per role."""
    speakers_by_role: dict[str, set[str]] = {}
    for t in turns:
        speakers_by_role.setdefault(t.role, set()).add(t.label_hash)
    return {role: len(hashes) for role, hashes in speakers_by_role.items()}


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
