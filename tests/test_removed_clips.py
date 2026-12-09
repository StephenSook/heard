"""Tests for the clip-removal list feature (data/removed_clips.txt + api/ask.py)."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from api.ask import Deps, ask, load_removed

# ---------------------------------------------------------------------------
# helpers shared with test_ask.py style
# ---------------------------------------------------------------------------

MEETINGS = {
    "C26": {
        "condition": "Sickle Cell Disease",
        "date": "February 7, 2014",
        "transcript_pdf_url": "https://example.org/c26-transcript.pdf",
    },
}


def _chunk(clip_id: str, words: list[str]) -> dict:
    parts = clip_id.split("-")
    ps, ls = int(parts[1]), int(parts[2])
    n = int(parts[3])
    return {
        "id": clip_id,
        "meeting_id": "C26",
        "video_id": f"vid{n}",
        "page_start": ps,
        "line_start": ls,
        "page_end": ps,
        "line_end": ls + 4,
        "start_second": 100.0 + n,
        "end_second": 130.0 + n,
        "words": words,
        "word_times": [100.0 + n + i for i in range(len(words))],
        "interpolated": False,
        "score": 1.0 / (n + 1),
        "label_hash": "do-not-return-this",
    }


ID_A = "C26-9-1-0"
ID_B = "C26-12-3-1"

RESULT_A = _chunk(ID_A, "the first passage about pain".split())
RESULT_B = _chunk(ID_B, "the second passage about pain".split())


class Fake:
    def __init__(self, results, rerank=1, judge="PLAY"):
        self._results = results
        self._rerank = rerank
        self._judge = judge
        self.rerank_calls: list[tuple] = []

    def screen(self, q):
        return "NONE"

    def search(self, q, k, meeting_id):
        return list(self._results)

    def rerank(self, q, passages):
        self.rerank_calls.append((q, passages))
        return self._rerank

    def judge(self, q, passage):
        return self._judge

    def deps(self, removed: frozenset[str] = frozenset()) -> Deps:
        return Deps(
            search=self.search,
            screen=self.screen,
            rerank=self.rerank,
            judge=self.judge,
            meetings=MEETINGS,
            removed=removed,
        )


# ---------------------------------------------------------------------------
# load_removed
# ---------------------------------------------------------------------------

def test_committed_file_loads_with_unique_ids(tmp_path):
    """The committed data/removed_clips.txt loads, and no id is listed twice.

    It started empty; since 2026-12-09 it also holds clips the maintainers removed
    because a speaker names themselves or a family member (see the comment in the file).
    """
    repo_root = Path(__file__).resolve().parent.parent
    path = repo_root / "data/removed_clips.txt"
    result = load_removed(path)
    lines = [l.strip() for l in path.read_text().splitlines() if l.strip() and not l.strip().startswith("#")]
    assert len(lines) == len(result)
    assert "C23-94-18-0" in result


def test_valid_id_and_comments(tmp_path):
    p = tmp_path / "removed.txt"
    p.write_text(
        textwrap.dedent("""\
            # a comment
            C11-71-17-137
            # another comment

        """),
        encoding="utf-8",
    )
    assert load_removed(p) == frozenset({"C11-71-17-137"})


def test_malformed_line_raises_with_line_number(tmp_path):
    p = tmp_path / "removed.txt"
    p.write_text(
        textwrap.dedent("""\
            C26-9-1-0
            not-a-valid-id
        """),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="line 2"):
        load_removed(p)


# ---------------------------------------------------------------------------
# ask() with removed clips
# ---------------------------------------------------------------------------

def test_removed_clip_not_sent_to_rerank():
    """With the first result removed, ask() must not pass its words to rerank."""
    fake = Fake(results=[RESULT_A, RESULT_B], rerank=1, judge="PLAY")
    deps = fake.deps(removed=frozenset({ID_A}))
    result = ask("how do people handle pain", deps)
    assert result["status"] == "play"
    # rerank must have been called with only result B's passage
    assert fake.rerank_calls, "rerank was never called"
    _q, passages = fake.rerank_calls[0]
    removed_words = " ".join(RESULT_A["words"])
    assert removed_words not in passages, (
        "removed clip's words were passed to rerank"
    )


def test_removed_clip_not_returned():
    """ask() must never return the removed clip."""
    fake = Fake(results=[RESULT_A, RESULT_B], rerank=1, judge="PLAY")
    deps = fake.deps(removed=frozenset({ID_A}))
    result = ask("how do people handle pain", deps)
    assert result.get("clip", {}).get("id") != ID_A


def test_all_removed_returns_silent():
    """When every result is removed, ask() returns status silent."""
    fake = Fake(results=[RESULT_A, RESULT_B], rerank=1, judge="PLAY")
    deps = fake.deps(removed=frozenset({ID_A, ID_B}))
    result = ask("how do people handle pain", deps)
    assert result["status"] == "silent"


def test_corpus_change_2026_12_09_meetings_and_removals():
    """The 2026-12-09 corpus change: four more meetings pass every gate, and the
    reviewed non-patient and name removals are on the list (counts pinned)."""
    import json
    gates = json.load(open("data/gates.json"))
    passed = {k for k, v in gates.items() if v.get("passed")}
    assert {"C03", "C07", "C15", "C22"} <= passed
    assert len(passed) == 24
    ids = load_removed(Path("data/removed_clips.txt"))
    # 1505 after the name and role reviews, plus 48 work-role clips from the
    # 2026-12-09 phrase scan (8 speaker turns; see the list's last comment).
    assert len(ids) == 1553
    # interpreted Chagas turns and an FDA office director's welcome never play
    assert "C07-63-17-0" in ids
    assert "C12-15-12-0" in ids


def test_work_role_scan_2026_12_09():
    """The phrase scan's work-role turns are removed; a patient who is also a
    clinician and speaks about their own illness stays in the index."""
    ids = load_removed(Path("data/removed_clips.txt"))
    for turn_start in ("C24-20-18-0", "C24-20-18-290", "C09-99-2-0", "C09-116-14-0",
                       "C24-225-11-0", "C13-201-5-0", "C13-208-10-0", "C11-199-1-0",
                       "C06-77-16-0"):
        assert turn_start in ids
    for kept in ("C01-108-15-209", "C02-59-4-282", "C10-80-14-0", "C27-69-7-67"):
        assert kept not in ids
