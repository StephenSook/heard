"""pipeline/index.py -- build the search index from offsets + cell caches."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Callable

import numpy as np

from pipeline.chunks import chunks_for_record
from pipeline.lines import Row, body_rows, pair_cells
from pipeline.segment import Turn, segment
from pipeline.timing import normalize


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def turn_words(text: str) -> list[str]:
    """Return normalised, non-empty words from *text*."""
    return [w for w in text.split() if normalize(w)]


def cells_turns(cells_dir: Path) -> Callable[[str], list[Turn]]:
    """Return a function that loads turns for a meeting id from *cells_dir*."""

    def _turns_for(meeting_id: str) -> list[Turn]:
        path = cells_dir / f"{meeting_id}.cells.json"
        cells = json.loads(path.read_text())
        return segment(pair_cells(cells), meeting_id)

    return _turns_for


def cells_rows(cells_dir: Path) -> Callable[[str], list[Row]]:
    """Return a function that loads the body rows for a meeting id from *cells_dir*."""

    def _rows_for(meeting_id: str) -> list[Row]:
        path = cells_dir / f"{meeting_id}.cells.json"
        cells = json.loads(path.read_text())
        return body_rows(pair_cells(cells))

    return _rows_for


def word_lines(rows: list[Row], turn: Turn) -> list[tuple[int, int]]:
    """Return the (page, line) of each of the turn's words.

    Takes the rows from the turn's first line to its last, in order, splits each
    with turn_words, and keeps the last len(turn_words(turn.text)) words, which
    drops the speaker label on the first row.

    Raises:
        ValueError: if those words are not the turn's words.
    """
    lo = (turn.page_start, turn.line_start)
    hi = (turn.page_end, turn.line_end)
    words: list[str] = []
    where: list[tuple[int, int]] = []
    for row in rows:
        if lo <= (row.page, row.line) <= hi:
            for w in turn_words(row.text):
                words.append(w)
                where.append((row.page, row.line))
    expected = turn_words(turn.text)
    n = len(expected)
    if len(words) < n or words[len(words) - n:] != expected:
        raise ValueError(f"rows {lo} to {hi} do not end with the turn's {n} words")
    return where[len(where) - n:]


def build_chunks(
    offsets_dir: Path,
    turns_for: Callable[[str], list[Turn]],
    rows_for: Callable[[str], list[Row]] | None = None,
) -> tuple[list[dict], dict]:
    """Build chunk dicts from all offsets files.

    With *rows_for*, each chunk cites the transcript lines of its own first and
    last word (see word_lines); a record whose rows do not match its turn is
    skipped and counted in line_mismatch. Rows are loaded once per meeting.

    Returns:
        (chunks, stats) where stats keys are meetings, records, chunks, skipped,
        line_mismatch.
    """
    chunks: list[dict] = []
    stats = {"meetings": 0, "records": 0, "chunks": 0, "skipped": 0, "line_mismatch": 0}

    for offsets_file in sorted(offsets_dir.glob("*.jsonl")):
        meeting_id = offsets_file.stem
        stats["meetings"] += 1
        turns = turns_for(meeting_id)
        rows = rows_for(meeting_id) if rows_for is not None else None

        # Index participant turns by (page_start, line_start, page_end, line_end)
        turn_index: dict[tuple, Turn] = {}
        for t in turns:
            if t.role == "participant":
                key = (t.page_start, t.line_start, t.page_end, t.line_end)
                turn_index[key] = t

        for line in offsets_file.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            stats["records"] += 1

            key = (
                record["page_start"],
                record["line_start"],
                record["page_end"],
                record["line_end"],
            )
            turn = turn_index.get(key)
            if turn is None or len(turn_words(turn.text)) != record["n_words"]:
                stats["skipped"] += 1
                continue

            positions = None
            if rows is not None:
                try:
                    positions = word_lines(rows, turn)
                except ValueError:
                    stats["skipped"] += 1
                    stats["line_mismatch"] += 1
                    continue

            new_chunks = chunks_for_record(record, turn_words(turn.text), positions)
            chunks.extend(new_chunks)

    stats["chunks"] = len(chunks)
    return chunks, stats


def write_index(chunks: list[dict], embedder, out_dir: Path) -> None:
    """Write chunks.jsonl, vectors.npy, and stats.json to *out_dir*."""
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(out_dir / "chunks.jsonl", "w") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk) + "\n")

    texts = [" ".join(c["words"]) for c in chunks]
    vectors = embedder.encode(texts).astype(np.float32)
    np.save(str(out_dir / "vectors.npy"), vectors)

    dim = vectors.shape[1] if vectors.ndim == 2 and vectors.shape[0] > 0 else 0
    with open(out_dir / "stats.json", "w") as f:
        json.dump({"chunks": len(chunks), "dim": dim}, f)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the search index.")
    parser.add_argument("--offsets", default="data/offsets", type=Path)
    parser.add_argument("--cells", default="data/turns", type=Path)
    parser.add_argument("--out", default="data/index", type=Path)
    parser.add_argument("--model", default="models/granite-embedding-english-r2-int8", type=Path)
    args = parser.parse_args()

    from api.embed import Embedder
    embedder = Embedder(args.model)
    turns_for = cells_turns(args.cells)
    chunks, stats = build_chunks(args.offsets, turns_for, rows_for=cells_rows(args.cells))
    write_index(chunks, embedder, args.out)
    print(stats)


if __name__ == "__main__":
    main()
