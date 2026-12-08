"""tests/test_fetch.py -- unit tests for pipeline/fetch.py.

All tests use a fake opener; no network access is made.
"""
import hashlib
import textwrap
from pathlib import Path

import pytest

from pipeline.fetch import fetch_all

# A minimal but valid-looking PDF stub (>= 10 000 bytes, starts with %PDF-).
_GOOD_PDF = b"%PDF-1.4\n" + b"x" * 10_000


def _make_manifest(tmp_path: Path, rows: list[dict]) -> Path:
    """Write a minimal meetings.csv and return its path."""
    csv_path = tmp_path / "meetings.csv"
    header = "meeting_id,condition,date,video_ids,transcript_pdf_url,transcript_pages\n"
    lines = [
        f"{r['meeting_id']},Test,2024-01-01,vid,{r['transcript_pdf_url']},100\n"
        for r in rows
    ]
    csv_path.write_text(header + "".join(lines), encoding="utf-8")
    return csv_path


# ---------------------------------------------------------------------------
# (a) A good PDF is written and hashed correctly
# ---------------------------------------------------------------------------

def test_good_pdf_is_written_and_hashed(tmp_path):
    fda_url = "https://www.fda.gov/media/12345/download"

    def opener(url):
        if url == fda_url:
            return _GOOD_PDF
        raise OSError("unexpected url")

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M01", "transcript_pdf_url": fda_url}])
    out_dir = tmp_path / "raw"

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    assert len(results) == 1
    r = results[0]
    assert r["meeting_id"] == "M01"
    assert r["source"] == "fda"
    assert r["error"] is None
    assert r["bytes"] == len(_GOOD_PDF)
    assert r["sha256"] == hashlib.sha256(_GOOD_PDF).hexdigest()

    dest = out_dir / "M01.pdf"
    assert dest.exists()
    assert dest.read_bytes() == _GOOD_PDF


# ---------------------------------------------------------------------------
# (b) An HTML page (success response) is rejected; no file is written
# ---------------------------------------------------------------------------

def test_html_response_rejected(tmp_path):
    fda_url = "https://www.fda.gov/media/99999/download"
    html_body = b"<html><body>Not a PDF</body></html>" + b"y" * 10_000

    def opener(url):
        # Both FDA and Wayback return HTML.
        return html_body

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M02", "transcript_pdf_url": fda_url}])
    out_dir = tmp_path / "raw"

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    assert results[0]["source"] == "failed"
    assert not (out_dir / "M02.pdf").exists()
    assert not (out_dir / "M02.pdf.part").exists()


# ---------------------------------------------------------------------------
# (c) FDA URL fails; fallback to Wayback succeeds
# ---------------------------------------------------------------------------

def test_fda_fail_falls_back_to_wayback(tmp_path):
    fda_url = "https://www.fda.gov/media/77777/download"
    wayback_url = "https://web.archive.org/web/2026id_/" + fda_url

    def opener(url):
        if url == fda_url:
            raise OSError("HTTP 404")
        if url == wayback_url:
            return _GOOD_PDF
        raise OSError("unexpected url")

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M03", "transcript_pdf_url": fda_url}])
    out_dir = tmp_path / "raw"

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    r = results[0]
    assert r["source"] == "wayback"
    assert r["error"] is None
    assert (out_dir / "M03.pdf").exists()


# ---------------------------------------------------------------------------
# (d) Cached valid file is not re-fetched
# ---------------------------------------------------------------------------

def test_cached_file_is_not_refetched(tmp_path):
    fda_url = "https://www.fda.gov/media/55555/download"

    call_count = {"n": 0}

    def opener(url):
        call_count["n"] += 1
        return _GOOD_PDF

    out_dir = tmp_path / "raw"
    out_dir.mkdir()
    dest = out_dir / "M04.pdf"
    dest.write_bytes(_GOOD_PDF)

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M04", "transcript_pdf_url": fda_url}])

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    assert call_count["n"] == 0, "opener should not be called for a cached file"
    assert results[0]["source"] == "cached"


# ---------------------------------------------------------------------------
# (e) Both sources failing gives source "failed" and no file
# ---------------------------------------------------------------------------

def test_both_sources_failing(tmp_path):
    fda_url = "https://www.fda.gov/media/11111/download"

    def opener(url):
        raise OSError("connection refused")

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M05", "transcript_pdf_url": fda_url}])
    out_dir = tmp_path / "raw"

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    r = results[0]
    assert r["source"] == "failed"
    assert r["sha256"] is None
    assert not (out_dir / "M05.pdf").exists()
    assert not (out_dir / "M05.pdf.part").exists()


# ---------------------------------------------------------------------------
# (f) error field captures exception type and message on total failure
# ---------------------------------------------------------------------------

def test_error_contains_exception_info(tmp_path):
    fda_url = "https://www.fda.gov/media/22222/download"

    def opener(url):
        raise ConnectionError("timed out")

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M06", "transcript_pdf_url": fda_url}])
    out_dir = tmp_path / "raw"

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    r = results[0]
    assert r["source"] == "failed"
    assert "ConnectionError" in r["error"]
    assert "timed out" in r["error"]


# ---------------------------------------------------------------------------
# (g) error field says "not a PDF" when server returns non-PDF bytes
# ---------------------------------------------------------------------------

def test_error_not_a_pdf(tmp_path):
    fda_url = "https://www.fda.gov/media/33333/download"
    html_body = b"<html>ok</html>" + b"z" * 10_000

    def opener(url):
        return html_body

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M07", "transcript_pdf_url": fda_url}])
    out_dir = tmp_path / "raw"

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    r = results[0]
    assert r["source"] == "failed"
    assert "not a PDF" in r["error"]


# ---------------------------------------------------------------------------
# (h) source is "wayback" only when the wayback URL actually succeeded
# ---------------------------------------------------------------------------

def test_wayback_source_only_when_wayback_succeeds(tmp_path):
    fda_url = "https://www.fda.gov/media/44444/download"
    wayback_url = "https://web.archive.org/web/2026id_/" + fda_url

    def opener(url):
        if url == wayback_url:
            return _GOOD_PDF
        raise OSError("FDA down")

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M08", "transcript_pdf_url": fda_url}])
    out_dir = tmp_path / "raw"

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    r = results[0]
    assert r["source"] == "wayback"
    assert r["error"] is None


# ---------------------------------------------------------------------------
# (i) error includes both fda and wayback failure reasons
# ---------------------------------------------------------------------------

def test_error_includes_both_failure_reasons(tmp_path):
    fda_url = "https://www.fda.gov/media/66666/download"

    def opener(url):
        if "archive.org" in url:
            raise TimeoutError("wayback slow")
        raise ValueError("fda error")

    manifest = _make_manifest(tmp_path, [{"meeting_id": "M09", "transcript_pdf_url": fda_url}])
    out_dir = tmp_path / "raw"

    results = fetch_all(manifest, out_dir, opener=opener, pause_s=0)

    r = results[0]
    assert r["source"] == "failed"
    assert "fda:" in r["error"]
    assert "wayback:" in r["error"]
    assert "ValueError" in r["error"]
    assert "TimeoutError" in r["error"]
