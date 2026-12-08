"""pipeline/transcript_guard.py -- guard against transcript text entering git.

Usage:
    python -m pipeline.transcript_guard [--raw-dir data/raw] [--cache-dir data/turns] FILE ...

Exits 1 if any FILE contains 26 or more consecutive words that also appear as a
consecutive run in a transcript PDF found in --raw-dir. Exits 0 otherwise.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Token helpers
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"[A-Za-z0-9']+")


def tokens(text: str) -> list[str]:
    """Return a list of lowercased word tokens from text."""
    return [m.lower() for m in _TOKEN_RE.findall(text)]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def transcript_tokens(pdf: Path, cache_dir: Path) -> list[str]:
    """Return tokens for the body text of pdf, using a JSON cache.

    The cache file is cache_dir/<pdf stem>.tokens.json.
    If the cache does not exist it is built by running pdftotext and parsing
    with pipeline.lines.pdftotext_rows / body_rows.
    """
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{pdf.stem}.tokens.json"

    if cache_file.exists():
        return json.loads(cache_file.read_text())

    from pipeline.lines import body_rows, pdftotext_rows

    rows = pdftotext_rows(pdf)
    body = body_rows(rows)
    text = " ".join(r.text for r in body)
    toks = tokens(text)

    cache_file.write_text(json.dumps(toks))
    return toks


def window_set(toks: list[str], n: int = 26) -> set[str]:
    """Return every run of n consecutive tokens joined by single spaces."""
    if len(toks) < n:
        return set()
    return {" ".join(toks[i : i + n]) for i in range(len(toks) - n + 1)}


def find_runs(text: str, windows: set[str], n: int = 26) -> int:
    """Return how many n-token windows of tokens(text) are in windows."""
    if not windows:
        return 0
    toks = tokens(text)
    if len(toks) < n:
        return 0
    count = 0
    for i in range(len(toks) - n + 1):
        window = " ".join(toks[i : i + n])
        if window in windows:
            count += 1
    return count


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check files for transcript runs of 26+ consecutive words."
    )
    parser.add_argument(
        "--raw-dir",
        default="data/raw",
        help="Directory containing transcript PDFs (default: data/raw)",
    )
    parser.add_argument(
        "--cache-dir",
        default="data/turns",
        help="Directory for token caches (default: data/turns)",
    )
    parser.add_argument("files", nargs="*", metavar="FILE")
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir)
    cache_dir = Path(args.cache_dir)

    pdfs = sorted(raw_dir.glob("*.pdf")) if raw_dir.is_dir() else []

    if not pdfs:
        print(f"transcript guard: no transcripts in {raw_dir}; skipped")
        sys.exit(0)

    # Build combined window set across all PDFs.
    windows: set[str] = set()
    for pdf in pdfs:
        toks = transcript_tokens(pdf, cache_dir)
        windows |= window_set(toks)

    failed = False
    for filepath in args.files:
        path = Path(filepath)
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, ValueError):
            print(f"transcript guard: {filepath}: not valid UTF-8; skipped")
            continue

        count = find_runs(text, windows)
        if count > 0:
            print(f"{filepath}: {count} transcript runs of 26+ words")
            failed = True

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
