"""Drop clips on data/removed_clips.txt from a built search index, keeping rows aligned.

The API already never plays a listed clip; pruning keeps their words out of the deployed
function bundle as well, and keeps the bundle under Vercel's function size limit.

Usage: python scripts/prune_index.py [INDEX_DIR] [REMOVED_FILE]
  defaults: data/index data/removed_clips.txt
Rewrites chunks.jsonl, vectors.npy and stats.json in INDEX_DIR. Prints one summary line.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api.ask import load_removed  # noqa: E402


def prune(index_dir: Path, removed_file: Path) -> tuple[int, int]:
    removed = set(load_removed(removed_file))
    rows = [json.loads(line) for line in (index_dir / "chunks.jsonl").read_text().splitlines() if line.strip()]
    vectors = np.load(index_dir / "vectors.npy")
    if len(rows) != len(vectors):
        raise SystemExit(f"index rows {len(rows)} != vectors {len(vectors)}")
    keep = [i for i, r in enumerate(rows) if r["id"] not in removed]
    with open(index_dir / "chunks.jsonl", "w") as f:
        for i in keep:
            f.write(json.dumps(rows[i]) + "\n")
    np.save(index_dir / "vectors.npy", vectors[keep])
    stats_path = index_dir / "stats.json"
    stats = json.loads(stats_path.read_text()) if stats_path.exists() else {}
    stats["chunks"] = len(keep)
    stats["pruned"] = len(rows) - len(keep)
    stats_path.write_text(json.dumps(stats))
    return len(rows), len(keep)


def main(argv: list[str]) -> int:
    index_dir = Path(argv[1]) if len(argv) > 1 else Path("data/index")
    removed_file = Path(argv[2]) if len(argv) > 2 else Path("data/removed_clips.txt")
    before, after = prune(index_dir, removed_file)
    print(f"pruned {before - after} of {before} clips; {after} remain")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
