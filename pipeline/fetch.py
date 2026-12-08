"""pipeline/fetch.py -- download FDA PFDD transcript PDFs.

Usage:
    python -m pipeline.fetch
"""
import csv
import hashlib
import sys
import time
import urllib.request
from pathlib import Path
from typing import Callable, Optional

_MIN_PDF_BYTES = 10_000
_WAYBACK_PREFIX = "https://web.archive.org/web/2026id_/"
_HEADERS = {"User-Agent": "heard-ingest/0.1"}
_TIMEOUT = 60


def _default_opener(url: str) -> bytes:
    req = urllib.request.Request(url, headers=_HEADERS)
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
        return resp.read()


def _is_valid_pdf(data: bytes) -> bool:
    return data[:5] == b"%PDF-" and len(data) >= _MIN_PDF_BYTES


def _fetch_url(
    url: str, opener: Callable[[str], bytes]
) -> tuple[Optional[bytes], Optional[str]]:
    """Fetch url with opener.

    Returns (data, None) on success or (None, reason) on failure.
    reason is "<ExcType>: <message>" or "not a PDF: <first 8 bytes hex>".
    """
    try:
        data = opener(url)
        if _is_valid_pdf(data):
            return data, None
        first8 = data[:8].hex()
        return None, f"not a PDF: {first8}"
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def fetch_all(
    manifest: Path,
    out_dir: Path,
    opener: Optional[Callable[[str], bytes]] = None,
    pause_s: float = 2.0,
) -> list:
    """Fetch all PDFs listed in manifest CSV into out_dir.

    Returns a list of dicts with keys:
        meeting_id, source, bytes, sha256, error
    """
    if opener is None:
        opener = _default_opener

    out_dir.mkdir(parents=True, exist_ok=True)
    results = []

    with manifest.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)

    for row in rows:
        meeting_id = row["meeting_id"].strip()
        pdf_url = row["transcript_pdf_url"].strip()
        dest = out_dir / f"{meeting_id}.pdf"
        part = out_dir / f"{meeting_id}.pdf.part"

        # Cache hit: skip if the existing file is a valid PDF.
        if dest.exists():
            try:
                header = dest.read_bytes()[:5]
                if header == b"%PDF-":
                    sha = hashlib.sha256(dest.read_bytes()).hexdigest()
                    results.append(
                        dict(
                            meeting_id=meeting_id,
                            source="cached",
                            bytes=dest.stat().st_size,
                            sha256=sha,
                            error=None,
                        )
                    )
                    continue
            except OSError:
                pass

        # Try the FDA URL first.
        data, fda_error = _fetch_url(pdf_url, opener)
        source = "fda"
        time.sleep(pause_s)

        if data is None:
            # Fall back to Wayback Machine.
            wayback_url = _WAYBACK_PREFIX + pdf_url
            data, wayback_error = _fetch_url(wayback_url, opener)
            if data is not None:
                source = "wayback"
            time.sleep(pause_s)

        if data is None:
            error_msg = f"fda: {fda_error}; wayback: {wayback_error}"
            results.append(
                dict(
                    meeting_id=meeting_id,
                    source="failed",
                    bytes=0,
                    sha256=None,
                    error=error_msg,
                )
            )
            continue

        # Write atomically via .part file.
        part.write_bytes(data)
        part.rename(dest)

        sha = hashlib.sha256(data).hexdigest()
        results.append(
            dict(
                meeting_id=meeting_id,
                source=source,
                bytes=len(data),
                sha256=sha,
                error=None,
            )
        )

    return results


def main() -> None:
    repo_root = Path(__file__).parent.parent
    manifest = repo_root / "data" / "meetings.csv"
    out_dir = repo_root / "data" / "raw"

    results = fetch_all(manifest, out_dir)

    sha_lines = []
    any_failed = False

    for r in results:
        status = r["source"]
        if status == "failed":
            any_failed = True
            print(f"FAILED  {r['meeting_id']}  {r['error']}")
        else:
            print(f"OK      {r['meeting_id']}  {status}  {r['bytes']} bytes  {r['sha256']}")
            sha_lines.append(f"{r['sha256']}  {r['meeting_id']}.pdf")

    sha_lines.sort()
    sha_path = repo_root / "data" / "transcripts.sha256"
    sha_path.write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    sys.exit(1 if any_failed else 0)


if __name__ == "__main__":
    main()
