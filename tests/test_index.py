"""tests/test_index.py -- tests for pipeline/index.py and api/search.py."""

from __future__ import annotations

import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

from pipeline.index import build_chunks, turn_words, word_lines, write_index
from pipeline.lines import Row
from pipeline.segment import Turn
from pipeline.timing import normalize


# ---------------------------------------------------------------------------
# FakeEmbedder
# ---------------------------------------------------------------------------

def _hash_word(word: str) -> int:
    """Map a normalised word to one of 64 buckets."""
    n = normalize(word)
    if not n:
        return -1
    return int(hashlib.md5(n.encode()).hexdigest(), 16) % 64


class FakeEmbedder:
    """Deterministic embedder for tests: 64-dim bag-of-normalised-words."""

    DIM = 64

    def encode(self, texts: list[str]) -> np.ndarray:
        result = np.zeros((len(texts), self.DIM), dtype=np.float32)
        for i, text in enumerate(texts):
            for word in text.split():
                bucket = _hash_word(word)
                if bucket >= 0:
                    result[i, bucket] += 1.0
            norm = np.linalg.norm(result[i])
            if norm > 0:
                result[i] /= norm
        return result.astype(np.float32)


# ---------------------------------------------------------------------------
# Helpers for building test fixtures
# ---------------------------------------------------------------------------

def _make_turn(
    page_start: int,
    line_start: int,
    page_end: int,
    line_end: int,
    text: str,
    role: str = "participant",
    meeting_id: str = "mtg1",
) -> Turn:
    return Turn(
        meeting_id=meeting_id,
        label_hash="aabbccdd11223344",
        role=role,
        page_start=page_start,
        line_start=line_start,
        page_end=page_end,
        line_end=line_end,
        text=text,
    )


def _make_record(
    page_start: int,
    line_start: int,
    page_end: int,
    line_end: int,
    words: list[str],
    meeting_id: str = "mtg1",
    video_id: str = "vid1",
) -> dict:
    n = len(words)
    times = [round(1.0 + i * 0.5, 2) for i in range(n)]
    return {
        "meeting_id": meeting_id,
        "video_id": video_id,
        "page_start": page_start,
        "line_start": line_start,
        "page_end": page_end,
        "line_end": line_end,
        "start_second": 0.0,
        "end_second": float(n),
        "n_words": n,
        "word_times": times,
        "interpolated": False,
    }


# ---------------------------------------------------------------------------
# turn_words
# ---------------------------------------------------------------------------

def test_turn_words_basic():
    result = turn_words("Hello world foo bar")
    assert result == ["Hello", "world", "foo", "bar"]


def test_turn_words_drops_punctuation_only():
    result = turn_words("hello ... --- world")
    assert result == ["hello", "world"]


# ---------------------------------------------------------------------------
# build_chunks
# ---------------------------------------------------------------------------

def _sentences(n_words: int) -> list[str]:
    """Return a list of *n_words* words forming complete sentences."""
    words = []
    for i in range(n_words):
        if (i + 1) % 15 == 0:
            words.append("end.")
        else:
            words.append(f"word{i}")
    return words


def test_build_chunks_matching_record(tmp_path):
    """A matching record produces chunks; mismatched and missing are skipped."""
    offsets_dir = tmp_path / "offsets"
    offsets_dir.mkdir()

    # 30 words forming sentences
    words = _sentences(30)
    # Matching turn: role participant, same location, same word count
    good_turn = _make_turn(1, 1, 1, 30, " ".join(words))

    # Record with no matching turn (line_start=99)
    no_match_record = _make_record(5, 99, 5, 110, ["word"] * 15)
    # Record with wrong n_words (turn has 30 words but record says 20)
    wrong_nwords_record = _make_record(1, 1, 1, 30, ["word"] * 20)
    wrong_nwords_record["n_words"] = 20  # intentionally wrong
    # Matching record
    good_record = _make_record(1, 1, 1, 30, words)

    # Write offsets file
    offsets_file = offsets_dir / "mtg1.jsonl"
    with open(offsets_file, "w") as f:
        f.write(json.dumps(no_match_record) + "\n")
        f.write(json.dumps(wrong_nwords_record) + "\n")
        f.write(json.dumps(good_record) + "\n")

    def turns_for(meeting_id: str) -> list[Turn]:
        return [good_turn]

    chunks, stats = build_chunks(offsets_dir, turns_for)

    assert stats["meetings"] == 1
    assert stats["records"] == 3
    assert stats["skipped"] == 2
    assert len(chunks) > 0
    assert stats["chunks"] == len(chunks)


def test_build_chunks_non_participant_skipped(tmp_path):
    """Turns with role != 'participant' are not indexed."""
    offsets_dir = tmp_path / "offsets"
    offsets_dir.mkdir()

    words = _sentences(30)
    staff_turn = _make_turn(1, 1, 1, 30, " ".join(words), role="staff")
    good_record = _make_record(1, 1, 1, 30, words)

    offsets_file = offsets_dir / "mtg1.jsonl"
    offsets_file.write_text(json.dumps(good_record) + "\n")

    def turns_for(meeting_id: str) -> list[Turn]:
        return [staff_turn]

    chunks, stats = build_chunks(offsets_dir, turns_for)
    assert stats["skipped"] == 1
    assert len(chunks) == 0


# ---------------------------------------------------------------------------
# word_lines and build_chunks with rows (B14g)
# ---------------------------------------------------------------------------

def test_word_lines_skips_the_label_on_the_first_row():
    rows = [
        Row(5, 2, "before this turn"),
        Row(5, 3, "MS. A: hello there"),
        Row(5, 4, "how are you"),
        Row(5, 5, "after this turn"),
    ]
    turn = _make_turn(5, 3, 5, 4, "hello there how are you")
    assert word_lines(rows, turn) == [(5, 3), (5, 3), (5, 4), (5, 4), (5, 4)]


def test_word_lines_raises_when_rows_do_not_end_with_the_turn_words():
    rows = [Row(5, 3, "MS. A: hello there"), Row(5, 4, "how are they")]
    turn = _make_turn(5, 3, 5, 4, "hello there how are you")
    with pytest.raises(ValueError):
        word_lines(rows, turn)


def test_word_lines_raises_when_rows_hold_fewer_words():
    rows = [Row(5, 4, "how are you")]
    turn = _make_turn(5, 3, 5, 4, "hello there how are you")
    with pytest.raises(ValueError):
        word_lines(rows, turn)


def test_build_chunks_takes_line_spans_from_rows(tmp_path):
    offsets_dir = tmp_path / "offsets"
    offsets_dir.mkdir()

    words = _sentences(90)
    good_turn = _make_turn(2, 1, 2, 9, " ".join(words))
    good_rows = [
        Row(2, i + 1, ("MR. B: " if i == 0 else "") + " ".join(words[i * 10:(i + 1) * 10]))
        for i in range(9)
    ]
    other_words = _sentences(30)
    bad_turn = _make_turn(3, 1, 3, 3, " ".join(other_words))
    bad_rows = [Row(3, i + 1, " ".join(["zzz"] * 10)) for i in range(3)]

    offsets_file = offsets_dir / "mtg1.jsonl"
    with open(offsets_file, "w") as f:
        f.write(json.dumps(_make_record(2, 1, 2, 9, words)) + "\n")
        f.write(json.dumps(_make_record(3, 1, 3, 3, other_words)) + "\n")

    loads = []

    def rows_for(meeting_id: str) -> list[Row]:
        loads.append(meeting_id)
        return good_rows + bad_rows

    chunks, stats = build_chunks(offsets_dir, lambda m: [good_turn, bad_turn], rows_for=rows_for)

    assert loads == ["mtg1"]
    assert stats["line_mismatch"] == 1
    assert stats["skipped"] == 1
    assert [c["id"] for c in chunks] == ["mtg1-2-1-0", "mtg1-2-1-60"]
    assert (chunks[0]["page_start"], chunks[0]["line_start"]) == (2, 1)
    assert (chunks[0]["page_end"], chunks[0]["line_end"]) == (2, 6)
    assert (chunks[1]["page_start"], chunks[1]["line_start"]) == (2, 7)
    assert (chunks[1]["page_end"], chunks[1]["line_end"]) == (2, 9)


def test_build_chunks_without_rows_counts_no_line_mismatch(tmp_path):
    offsets_dir = tmp_path / "offsets"
    offsets_dir.mkdir()
    words = _sentences(30)
    (offsets_dir / "mtg1.jsonl").write_text(json.dumps(_make_record(1, 1, 1, 30, words)) + "\n")
    chunks, stats = build_chunks(offsets_dir, lambda m: [_make_turn(1, 1, 1, 30, " ".join(words))])
    assert stats["line_mismatch"] == 0
    assert chunks and all((c["page_end"], c["line_end"]) == (1, 30) for c in chunks)


# ---------------------------------------------------------------------------
# write_index
# ---------------------------------------------------------------------------

def test_write_index_creates_files(tmp_path):
    """write_index creates chunks.jsonl, vectors.npy, and stats.json."""
    words = _sentences(30)
    chunk = {
        "id": "mtg1-1-1-0",
        "meeting_id": "mtg1",
        "video_id": "vid1",
        "page_start": 1,
        "line_start": 1,
        "start_second": 0.5,
        "end_second": 15.0,
        "words": words,
        "word_times": [round(0.5 + i * 0.5, 2) for i in range(30)],
        "interpolated": False,
    }

    out_dir = tmp_path / "index"
    write_index([chunk], FakeEmbedder(), out_dir)

    assert (out_dir / "chunks.jsonl").exists()
    assert (out_dir / "vectors.npy").exists()
    assert (out_dir / "stats.json").exists()

    vectors = np.load(str(out_dir / "vectors.npy"))
    assert vectors.shape == (1, 64)
    assert vectors.dtype == np.float32

    stats = json.loads((out_dir / "stats.json").read_text())
    assert stats["chunks"] == 1
    assert stats["dim"] == 64


def test_write_index_multiple_chunks(tmp_path):
    """vectors.npy has shape (n, 64) for n chunks."""
    chunks = []
    for i in range(3):
        words = _sentences(30)
        chunks.append({
            "id": f"mtg1-1-{i}-0",
            "meeting_id": "mtg1",
            "video_id": "vid1",
            "page_start": 1,
            "line_start": i,
            "start_second": float(i),
            "end_second": float(i + 15),
            "words": words,
            "word_times": [round(i + j * 0.5, 2) for j in range(30)],
            "interpolated": False,
        })

    out_dir = tmp_path / "index"
    write_index(chunks, FakeEmbedder(), out_dir)

    vectors = np.load(str(out_dir / "vectors.npy"))
    assert vectors.shape == (3, 64)


# ---------------------------------------------------------------------------
# Searcher tests
# ---------------------------------------------------------------------------

def _build_test_index(tmp_path: Path) -> Path:
    """Build an index with 4 hand-built chunks and return the index dir."""
    from pipeline.index import write_index

    def _chunk(cid: str, words: list[str]) -> dict:
        n = len(words)
        return {
            "id": cid,
            "meeting_id": "mtg1",
            "video_id": "vid1",
            "page_start": 1,
            "line_start": 1,
            "start_second": 0.0,
            "end_second": float(n),
            "words": words,
            "word_times": [float(j) for j in range(n)],
            "interpolated": False,
        }

    chest = "chest pain at night woke me up and I could not breathe".split()
    pump = "the pump failed on Tuesday and water flooded the basement floor".split()
    zymurgy = "zymurgy is the study of fermentation processes used in brewing".split()
    unrelated = "the committee reviewed the annual financial budget report today".split()

    chunks = [
        _chunk("chest-0", chest),
        _chunk("pump-0", pump),
        _chunk("zymurgy-0", zymurgy),
        _chunk("unrelated-0", unrelated),
    ]
    index_dir = tmp_path / "index"
    write_index(chunks, FakeEmbedder(), index_dir)
    return index_dir


def test_searcher_chest_pain_first(tmp_path):
    from api.search import Searcher
    index_dir = _build_test_index(tmp_path)
    searcher = Searcher(index_dir, FakeEmbedder())
    results = searcher.search("chest pain at night")
    assert len(results) > 0
    assert results[0]["id"] == "chest-0"


def test_searcher_zymurgy_first(tmp_path):
    from api.search import Searcher
    index_dir = _build_test_index(tmp_path)
    searcher = Searcher(index_dir, FakeEmbedder())
    results = searcher.search("zymurgy")
    assert len(results) > 0
    assert results[0]["id"] == "zymurgy-0"


def test_searcher_blank_returns_empty(tmp_path):
    from api.search import Searcher
    index_dir = _build_test_index(tmp_path)
    searcher = Searcher(index_dir, FakeEmbedder())
    assert searcher.search("   ") == []
    assert searcher.search("!!!") == []


def test_searcher_k_limits_results(tmp_path):
    from api.search import Searcher
    index_dir = _build_test_index(tmp_path)
    searcher = Searcher(index_dir, FakeEmbedder())
    results = searcher.search("chest pain pump zymurgy committee", k=2)
    assert len(results) <= 2


def test_searcher_results_have_float_score(tmp_path):
    from api.search import Searcher
    index_dir = _build_test_index(tmp_path)
    searcher = Searcher(index_dir, FakeEmbedder())
    results = searcher.search("chest pain")
    for r in results:
        assert "score" in r
        assert isinstance(r["score"], float)


def _build_two_meeting_index(tmp_path: Path) -> Path:
    """Six chunks over two meetings: C02 and C26."""
    from pipeline.index import write_index

    texts = {
        "C02-1-1-0": ("C02", "chest pain at night woke me up and I could not breathe"),
        "C02-2-1-0": ("C02", "brain fog made it hard to read a page of a book"),
        "C02-3-1-0": ("C02", "the committee reviewed the annual financial budget report"),
        "C26-1-1-0": ("C26", "chest pain during a crisis sent me to the hospital twice"),
        "C26-2-1-0": ("C26", "hydroxyurea helped my pain but made me tired at night"),
        "C26-3-1-0": ("C26", "zymurgy is the study of fermentation used in brewing"),
    }
    chunks = []
    for cid, (mid, text) in texts.items():
        words = text.split()
        chunks.append({
            "id": cid, "meeting_id": mid, "video_id": "vid", "page_start": 1, "line_start": 1,
            "start_second": 0.0, "end_second": float(len(words)), "words": words,
            "word_times": [float(j) for j in range(len(words))], "interpolated": False,
        })
    index_dir = tmp_path / "index2"
    write_index(chunks, FakeEmbedder(), index_dir)
    return index_dir


def test_searcher_meeting_id_keeps_only_that_meeting(tmp_path):
    from api.search import Searcher
    searcher = Searcher(_build_two_meeting_index(tmp_path), FakeEmbedder())
    for mid in ("C02", "C26"):
        results = searcher.search("chest pain at night", k=10, meeting_id=mid)
        assert results
        assert all(r["meeting_id"] == mid for r in results)
    assert searcher.search("chest pain crisis hospital", k=10, meeting_id="C26")[0]["id"] == "C26-1-1-0"
    assert searcher.search("chest pain crisis hospital", k=10, meeting_id="C02")[0]["id"] == "C02-1-1-0"


def test_searcher_unknown_meeting_id_returns_empty(tmp_path):
    from api.search import Searcher
    searcher = Searcher(_build_two_meeting_index(tmp_path), FakeEmbedder())
    assert searcher.search("chest pain", meeting_id="C99") == []


def test_searcher_meeting_id_none_is_unchanged(tmp_path):
    from api.search import Searcher
    searcher = Searcher(_build_two_meeting_index(tmp_path), FakeEmbedder())
    for q in ("chest pain at night", "zymurgy", "pain"):
        assert searcher.search(q, k=10, meeting_id=None) == searcher.search(q, k=10)
    many = searcher.search("chest pain at night", k=10)
    assert {r["meeting_id"] for r in many} == {"C02", "C26"}
