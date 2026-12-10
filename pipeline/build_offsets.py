"""pipeline/build_offsets.py -- build per-turn offset records for all meetings.

Usage:
    python -m pipeline.build_offsets --timing-dir PATH [--only C26 C29]

Outputs:
    data/offsets/<meeting_id>.jsonl  -- one record per participant turn (passes gate only)
    data/roles/<meeting_id>.json     -- {label_hash: role} map
    data/gates.json                  -- merged gate results (sorted keys)

Exit code 1 if any processed meeting fails its gates.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pipeline.align import (
    align,
    backward_jumps,
    clip_bounds,
    coverage,
    long_turn_start_found,
    word_times,
)
from pipeline.lines import Row, body_rows, docling_cells, gate, pair_cells, pdftotext_rows
from pipeline.segment import participant_turns, role_counts, segment, write_roles
from pipeline.timing import meeting_words, normalize, tokens

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

_DATA_DIR = Path("data")
_OFFSETS_DIR = _DATA_DIR / "offsets"
_ROLES_DIR = _DATA_DIR / "roles"
_GATES_PATH = _DATA_DIR / "gates.json"
_CACHE_DIR = _DATA_DIR / "turns"
_RAW_DIR = _DATA_DIR / "raw"


# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------


def _load_cell_cache(cache_path: Path) -> list[dict] | None:
    """Load cached Docling cells from a JSON file.

    Cache format: list of {"page", "x", "y", "text", "width"} dicts.
    Returns None if the file is missing or not a list of cell dicts.
    """
    if not cache_path.exists():
        return None
    try:
        data = json.loads(cache_path.read_text())
        if not isinstance(data, list):
            return None
        for entry in data:
            if not isinstance(entry, dict) or not {"page", "x", "y", "text"}.issubset(entry):
                return None
        return data
    except (json.JSONDecodeError, TypeError, ValueError):
        return None


def _save_cell_cache(cache_path: Path, cells: list[dict]) -> None:
    """Save Docling cells to a JSON cache file."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cells))


# ---------------------------------------------------------------------------
# build_meeting
# ---------------------------------------------------------------------------


def build_meeting(
    row: dict,
    raw_dir: Path,
    timing_dir: Path,
    cache_dir: Path,
) -> tuple[list[dict], dict, list]:
    """Build offset records and gates dict for one meeting.

    Returns (records, gates_dict, turns).
    records is empty when the meeting fails its gates.
    """
    meeting_id: str = row["meeting_id"]
    video_ids: list[str] = row["video_ids"].split()
    pdf_path = raw_dir / f"{meeting_id}.pdf"

    gates: dict = {"meeting_id": meeting_id}

    # --- Docling cells (cached); rows derived via pair_cells each time ---
    cache_path = cache_dir / f"{meeting_id}.cells.json"
    cached_cells = _load_cell_cache(cache_path)
    if cached_cells is None:
        cached_cells = docling_cells(pdf_path)
        _save_cell_cache(cache_path, cached_cells)

    d_rows_raw = pair_cells(cached_cells)
    d_rows = body_rows(d_rows_raw)

    # --- pdftotext rows ---
    p_rows = body_rows(pdftotext_rows(pdf_path))

    # --- Gate: text agreement ---
    gate_result = gate(d_rows, p_rows)
    gates["text_differences"] = len(gate_result["text_differences"])
    gates["row_agreement"] = gate_result["row_agreement"]
    gates["duplicates_docling"] = gate_result["duplicates_a"]
    gates["duplicates_pdftotext"] = gate_result["duplicates_b"]

    # Pass all Docling rows (front matter included) so segment() can build the
    # roster from the cover pages; body_rows filtering is done inside segment().
    all_rows = d_rows_raw

    # --- Segment ---
    turns = segment(all_rows, meeting_id)
    p_turns = participant_turns(turns)

    # --- Token list ---
    # Build the full meeting token list (all turns, all roles), remembering each
    # turn's span as a range into t_tokens.
    t_tokens: list[str] = []
    turn_spans: list[range] = []
    for t in turns:
        turn_toks = tokens(t.text)
        start = len(t_tokens)
        t_tokens.extend(turn_toks)
        turn_spans.append(range(start, start + len(turn_toks)))

    # Build mapping from turn object identity to its span index.
    turn_to_span: dict[int, range] = {id(t): turn_spans[i] for i, t in enumerate(turns)}

    # --- Align ---
    words = meeting_words(video_ids, timing_dir)
    w_tokens = [normalize(w.word) for w in words]
    mapping = align(t_tokens, w_tokens)

    # --- Gates: coverage, long-turn starts, backward jumps ---
    cov = coverage(mapping)
    gates["coverage"] = round(cov, 4)

    # Long-turn starts: participant turns with >= 50 tokens.
    long_turn_total = 0
    long_turn_found_count = 0
    for t in p_turns:
        span = turn_to_span[id(t)]
        if len(span) >= 50:
            long_turn_total += 1
            if long_turn_start_found(span, mapping):
                long_turn_found_count += 1

    long_turn_share = (
        long_turn_found_count / long_turn_total if long_turn_total > 0 else 1.0
    )
    gates["long_turn_starts"] = {
        "found": long_turn_found_count,
        "total": long_turn_total,
        "share": round(long_turn_share, 4),
    }

    bj = backward_jumps(mapping, words)
    gates["backward_jumps"] = bj

    # --- Build records ---
    records: list[dict] = []
    dropped_low_match = 0
    dropped_no_start = 0
    dropped_bad_bounds = 0

    # Build an index of participant turns to their position in the full turns list.
    p_turn_abs_indices = [i for i, t in enumerate(turns) if t.role == "participant"]

    for idx_in_p, t in enumerate(p_turns):
        span = turn_to_span[id(t)]
        n_turn_toks = len(span)

        # match_share: fraction of this turn's tokens that are matched.
        matched = sum(1 for i in span if i < len(mapping) and mapping[i] is not None)
        match_share = matched / n_turn_toks if n_turn_toks > 0 else 0.0
        if match_share < 0.6:
            dropped_low_match += 1
            continue

        # Determine next span: the turn immediately after this one in the full list.
        abs_idx = p_turn_abs_indices[idx_in_p]
        next_abs_idx = abs_idx + 1
        next_span: range | None = None
        if next_abs_idx < len(turns):
            next_span = turn_to_span[id(turns[next_abs_idx])]

        bounds = clip_bounds(span, next_span, mapping, words)
        if bounds is None:
            dropped_no_start += 1
            continue

        start_s = bounds["start_s"]
        end_s = bounds["end_s"]
        video_id = bounds["video_id"]
        interpolated = bounds["interpolated"]

        if end_s <= start_s:
            dropped_bad_bounds += 1
            continue

        wt = word_times(span, mapping, words)
        n_words_val = len(wt)

        records.append({
            "meeting_id": meeting_id,
            "video_id": video_id,
            "start_second": start_s,
            "end_second": end_s,
            "page_start": t.page_start,
            "line_start": t.line_start,
            "page_end": t.page_end,
            "line_end": t.line_end,
            "role": t.role,
            "label_hash": t.label_hash,
            "interpolated": interpolated,
            "match_share": round(match_share, 2),
            "n_words": n_words_val,
            "word_times": wt,
        })

    gates["records"] = len(records)
    gates["dropped_low_match"] = dropped_low_match
    gates["dropped_no_start"] = dropped_no_start
    gates["dropped_bad_bounds"] = dropped_bad_bounds
    gates["speakers"] = role_counts(turns)

    # Every record must have page and line coordinates.
    all_have_coords = all(
        rec["page_start"] and rec["line_start"] and rec["page_end"] and rec["line_end"]
        for rec in records
    )

    # Staff check: roles dict must contain at least one "staff" speaker.
    has_staff = gates["speakers"].get("staff", 0) > 0

    gates["passed"] = bool(
        gates["text_differences"] == 0
        and gates["row_agreement"] >= 0.98
        and gates["duplicates_docling"] == 0
        and gates["duplicates_pdftotext"] == 0
        and cov >= 0.90
        and long_turn_share >= 0.95
        and bj == 0
        and has_staff
        and (all_have_coords if records else True)
    )

    if not gates["passed"]:
        return [], gates, turns

    return records, gates, turns


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build per-turn offset records for all (or selected) meetings."
    )
    parser.add_argument(
        "--timing-dir",
        required=True,
        type=Path,
        help="Directory containing per-video whisper.cpp JSON timing files.",
    )
    parser.add_argument(
        "--only",
        nargs="*",
        metavar="ID",
        default=None,
        help="Process only these meeting ids (e.g. --only C26 C29).",
    )
    args = parser.parse_args()

    timing_dir: Path = args.timing_dir
    only: set[str] | None = set(args.only) if args.only else None

    # Load meeting manifest.
    import csv

    manifest_path = _DATA_DIR / "meetings.csv"
    with manifest_path.open() as fh:
        reader = csv.DictReader(fh)
        meetings = list(reader)

    if only:
        meetings = [m for m in meetings if m["meeting_id"] in only]

    # Refuse before touching any file when no selected meeting has its timing files:
    # the usual cause is pointing --timing-dir at the empty data/timing placeholder.
    def has_timing(m: dict) -> bool:
        return all((timing_dir / f"{vid}.json").exists() for vid in m["video_ids"].split())

    if not timing_dir.is_dir() or not any(has_timing(m) for m in meetings):
        print(
            f"No whisper.cpp timing files found in {timing_dir} for the selected meetings. "
            "Build them first (see README); nothing was changed.",
            file=sys.stderr,
        )
        sys.exit(2)

    _OFFSETS_DIR.mkdir(parents=True, exist_ok=True)
    _ROLES_DIR.mkdir(parents=True, exist_ok=True)
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)

    all_gates: dict = {}
    # Load existing gates file so we preserve results for meetings we don't re-run.
    if _GATES_PATH.exists():
        try:
            all_gates = json.loads(_GATES_PATH.read_text())
        except (json.JSONDecodeError, OSError):
            all_gates = {}

    any_failed = False

    for meeting in meetings:
        mid = meeting["meeting_id"]
        video_ids = meeting["video_ids"].split()

        # A missing input is not a failed meeting: keep its committed offsets file and
        # gate entry as they are, and make the run exit non-zero so the gap is seen.
        missing_timing = any(
            not (timing_dir / f"{vid}.json").exists() for vid in video_ids
        )
        if missing_timing:
            print(f"[skip] {mid}: timing files missing; offsets and gate left unchanged", file=sys.stderr)
            any_failed = True
            continue

        pdf_path = _RAW_DIR / f"{mid}.pdf"
        if not pdf_path.exists():
            print(f"[skip] {mid}: PDF not found at {pdf_path}; offsets and gate left unchanged", file=sys.stderr)
            any_failed = True
            continue

        print(f"[run]  {mid} ...", end=" ", flush=True)
        try:
            records, gates, turns = build_meeting(meeting, _RAW_DIR, timing_dir, _CACHE_DIR)
        except Exception as exc:
            # A crash is not a gate result: keep the committed offsets and gate entry.
            print(f"ERROR: {mid}: {exc}; offsets and gate left unchanged", file=sys.stderr)
            any_failed = True
            continue

        # Write roles (always, regardless of gate result).
        write_roles(mid, turns, _DATA_DIR)

        all_gates[mid] = gates

        if gates["passed"]:
            out_path = _OFFSETS_DIR / f"{mid}.jsonl"
            # Write beside the file, then swap it in, so a failed write (full disk,
            # crash) never leaves a truncated offsets file behind the old gate.
            tmp_path = out_path.with_name(out_path.name + ".tmp")
            try:
                with tmp_path.open("w") as fh:
                    for rec in records:
                        fh.write(json.dumps(rec) + "\n")
                tmp_path.replace(out_path)
            finally:
                if tmp_path.exists():
                    tmp_path.unlink()
            print(f"OK ({len(records)} records)")
        else:
            # Remove any stale offsets file from an earlier passing run.
            stale = _OFFSETS_DIR / f"{mid}.jsonl"
            if stale.exists():
                stale.unlink()
            print(f"FAIL (gates: {gates})", file=sys.stderr)
            any_failed = True

    # Merge gates into data/gates.json (sorted keys).
    _GATES_PATH.write_text(json.dumps(dict(sorted(all_gates.items())), indent=2) + "\n")

    if any_failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
