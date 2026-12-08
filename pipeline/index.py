"""pipeline/index.py -- build the search index from offsets + cell caches."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Callable

import numpy as np

from pipeline.chunks import chunks_for_record
from pipeline.lines import pair_cells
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


def build_chunks(
    offsets_dir: Path,
    turns_for: Callable[[str], list[Turn]],
) -> tuple[list[dict], dict]:
    """Build chunk dicts from all offsets files.

    Returns:
        (chunks, stats) where stats keys are meetings, records, chunks, skipped.
    """
    chunks: list[dict] = []
    stats = {"meetings": 0, "records": 0, "chunks": 0, "skipped": 0}

    for offsets_file in sorted(offsets_dir.glob("*.jsonl")):
        meeting_id = offsets_file.stem
        stats["meetings"] += 1
        turns = turns_for(meeting_id)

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

            new_chunks = chunks_for_record(record, turn_words(turn.text))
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
    chunks, stats = build_chunks(args.offsets, turns_for)
    write_index(chunks, embedder, args.out)
    print(stats)


if __name__ == "__main__":
    main()
