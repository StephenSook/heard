"""tests/test_align.py -- tests for pipeline/timing.py and pipeline/align.py.

All words and text are synthetic. No real transcript text is used.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from pipeline.timing import Word, whisper_words, meeting_words, normalize, tokens
from pipeline.align import (
    align,
    coverage,
    backward_jumps,
    clip_bounds,
    long_turn_start_found,
    word_times,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_words(seq: list[str], video_id: str = "vid1", base: float = 0.0) -> list[Word]:
    """Create a list of Word objects with 1-second spacing starting at base."""
    return [
        Word(video_id=video_id, word=w, start=base + i, end=base + i + 0.9)
        for i, w in enumerate(seq)
    ]


def _tok(text: str) -> list[str]:
    return tokens(text)


# ---------------------------------------------------------------------------
# normalize / tokens
# ---------------------------------------------------------------------------

def test_normalize_lowercases_and_strips():
    assert normalize("Hello!") == "hello"
    assert normalize("FDA") == "fda"
    assert normalize("can't") == "cant"


def test_normalize_digit_pass():
    assert normalize("2024") == "2024"


def test_tokens_drops_empty():
    result = tokens("--- ... !!!")
    assert result == []


def test_tokens_basic():
    result = tokens("Hello, World!")
    assert result == ["hello", "world"]


# ---------------------------------------------------------------------------
# whisper_words
# ---------------------------------------------------------------------------

def test_whisper_words_skips_empty_first_segment(tmp_path):
    """whisper_words skips the empty first segment (empty text after strip)."""
    data = {
        "transcription": [
            {"offsets": {"from": 0, "to": 100}, "text": ""},
            {"offsets": {"from": 100, "to": 200}, "text": " hello"},
            {"offsets": {"from": 200, "to": 300}, "text": " world"},
        ]
    }
    p = tmp_path / "vid1.json"
    p.write_text(json.dumps(data))
    result = whisper_words(p, "vid1")
    assert len(result) == 2
    assert result[0].word == "hello"
    assert result[1].word == "world"


def test_whisper_words_skips_whitespace_only_segment(tmp_path):
    """Segments with only whitespace are also skipped."""
    data = {
        "transcription": [
            {"offsets": {"from": 0, "to": 50}, "text": "   "},
            {"offsets": {"from": 50, "to": 150}, "text": " cat"},
        ]
    }
    p = tmp_path / "vid2.json"
    p.write_text(json.dumps(data))
    result = whisper_words(p, "vid2")
    assert len(result) == 1
    assert result[0].word == "cat"


def test_whisper_words_ms_to_seconds(tmp_path):
    """Offsets in ms are converted to seconds."""
    data = {
        "transcription": [
            {"offsets": {"from": 1000, "to": 2000}, "text": " test"},
        ]
    }
    p = tmp_path / "v.json"
    p.write_text(json.dumps(data))
    result = whisper_words(p, "v")
    assert result[0].start == pytest.approx(1.0)
    assert result[0].end == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# meeting_words
# ---------------------------------------------------------------------------

def test_meeting_words_raises_for_missing_video(tmp_path):
    """meeting_words raises FileNotFoundError naming the missing video id."""
    with pytest.raises(FileNotFoundError, match="missing_vid"):
        meeting_words(["missing_vid"], tmp_path)


def test_meeting_words_concatenates_in_order(tmp_path):
    """meeting_words concatenates words from multiple videos in manifest order."""
    for vid, word in [("v1", "alpha"), ("v2", "beta")]:
        data = {
            "transcription": [
                {"offsets": {"from": 0, "to": 500}, "text": f" {word}"},
            ]
        }
        (tmp_path / f"{vid}.json").write_text(json.dumps(data))

    result = meeting_words(["v1", "v2"], tmp_path)
    assert len(result) == 2
    assert result[0].word == "alpha"
    assert result[0].video_id == "v1"
    assert result[1].word == "beta"
    assert result[1].video_id == "v2"


# ---------------------------------------------------------------------------
# align -- exact match of identical sequences
# ---------------------------------------------------------------------------

def test_align_identical_sequences():
    """Identical token sequences align perfectly."""
    seq = "apple banana cherry date elderberry fig grape".split()
    t = seq[:]
    w = seq[:]
    mapping = align(t, w)
    assert len(mapping) == len(t)
    assert all(mapping[i] == i for i in range(len(t)))


def test_align_exact_long_sequence():
    """Longer identical sequence aligns; coverage is 1.0."""
    seq = [f"word{i}" for i in range(50)]
    mapping = align(seq, seq)
    assert coverage(mapping) == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# align -- deletion and insertion inside a gap
# ---------------------------------------------------------------------------

def test_align_deletion_inside_gap():
    """Transcript has a deletion relative to words; surrounding tokens still align."""
    # transcript: a b c [d missing] e f g   (d dropped from transcript)
    # words:      a b c d e f g
    words_seq = "a b c d e f g".split()
    trans_seq = "a b c e f g".split()
    mapping = align(trans_seq, words_seq)
    # 'a' maps to 0, 'b' to 1, 'c' to 2, 'e' to 4, 'f' to 5, 'g' to 6
    assert mapping[0] == 0  # a
    assert mapping[1] == 1  # b
    assert mapping[2] == 2  # c
    assert mapping[3] == 4  # e (skips d at index 3)
    assert mapping[4] == 5  # f
    assert mapping[5] == 6  # g


def test_align_insertion_inside_gap():
    """Words have an extra token (insertion) relative to transcript; alignment holds."""
    # transcript: a b c e f g
    # words:      a b c X e f g   (X inserted in words)
    trans_seq = "a b c e f g".split()
    words_seq = "a b c X e f g".split()
    mapping = align(trans_seq, words_seq)
    assert mapping[0] == 0  # a
    assert mapping[1] == 1  # b
    assert mapping[2] == 2  # c
    assert mapping[3] == 4  # e
    assert mapping[4] == 5  # f
    assert mapping[5] == 6  # g


# ---------------------------------------------------------------------------
# align -- repeated phrase is not an anchor
# ---------------------------------------------------------------------------

def test_repeated_phrase_not_anchor():
    """A 6-gram that occurs more than once is not used as an anchor."""
    # Repeated phrase "aa bb cc dd ee ff" appears twice in both sequences.
    phrase = "aa bb cc dd ee ff".split()
    t = phrase + ["gg", "hh"] + phrase + ["ii"]
    w = phrase + ["jj"] + phrase + ["kk"]
    mapping = align(t, w)
    # The repeated phrase is not an anchor; alignment may or may not succeed for
    # other tokens, but the mapping must be strictly increasing wherever not None.
    matched = [i for i, v in enumerate(mapping) if v is not None]
    for a, b in zip(matched, matched[1:]):
        assert mapping[a] < mapping[b], "mapping is not strictly increasing"


# ---------------------------------------------------------------------------
# align -- two-video meeting, clips stay in one video
# ---------------------------------------------------------------------------

def test_two_video_clips_stay_in_one_video():
    """clip_bounds for turns in a two-video meeting produces single-video clips."""
    # Build a word list: 10 words in vid1, then 10 words in vid2.
    words_v1 = _make_words([f"w{i}" for i in range(10)], video_id="vid1", base=0.0)
    words_v2 = _make_words([f"w{i}" for i in range(10)], video_id="vid2", base=0.0)
    all_words = words_v1 + words_v2

    # Token sequences that match the words.
    t_tokens = [f"w{i}" for i in range(10)] + [f"w{i}" for i in range(10)]
    w_tokens = [w.word for w in all_words]

    mapping = align(t_tokens, w_tokens)

    # First turn: tokens 0..9 (vid1 region)
    span1 = range(0, 10)
    span2 = range(10, 20)

    clip1 = clip_bounds(span1, span2, mapping, all_words)
    clip2 = clip_bounds(span2, None, mapping, all_words)

    assert clip1 is not None
    assert clip1["video_id"] == "vid1"

    assert clip2 is not None
    assert clip2["video_id"] == "vid2"


# ---------------------------------------------------------------------------
# clip_bounds -- unmatched turn start is interpolated
# ---------------------------------------------------------------------------

def test_unmatched_turn_start_interpolated():
    """When the first 5 tokens are unmatched, clip start is interpolated."""
    # mapping: tokens 0-4 unmatched, token 5 matched to word 5 (t=5.0),
    #          token 10 matched to word 10 (t=10.0); before-span match at token -1
    # We'll set up a range starting at index 3 (first 5 = 3,4,5,6,7).
    # Tokens 3..7 unmatched, token 2 matched before, token 8 matched after.
    words = _make_words([f"w{i}" for i in range(20)], video_id="v1", base=0.0)
    mapping: list[int | None] = [None] * 20
    mapping[2] = 2   # before span
    mapping[8] = 8   # after span (first matched after span start=3)

    span = range(3, 15)
    result = clip_bounds(span, None, mapping, words)

    assert result is not None
    assert result["interpolated"] is True
    # start_s should be max(0, interpolated_t - 0.7) > 0
    assert result["start_s"] >= 0.0


# ---------------------------------------------------------------------------
# clip_bounds -- span with no matched token returns None
# ---------------------------------------------------------------------------

def test_span_no_matched_token_returns_none():
    """clip_bounds returns None when no anchor before or after is in same video."""
    words = _make_words(["a", "b", "c"], video_id="v1")
    mapping: list[int | None] = [None, None, None]
    result = clip_bounds(range(0, 3), None, mapping, words)
    assert result is None


# ---------------------------------------------------------------------------
# backward_jumps
# ---------------------------------------------------------------------------

def test_backward_jumps_counts_planted_jump():
    """backward_jumps counts a planted backward time jump > 1 s."""
    # Three words in same video: t=5.0, t=3.8 (backward jump of 1.2 s), t=6.0
    words = [
        Word("v1", "a", 5.0, 5.9),
        Word("v1", "b", 3.8, 4.7),   # goes back 1.2 s -- should be counted
        Word("v1", "c", 6.0, 6.9),
    ]
    mapping: list[int | None] = [0, 1, 2]
    assert backward_jumps(mapping, words) == 1


def test_backward_jumps_ignores_small_regression():
    """A backward move smaller than limit_s is not counted."""
    words = [
        Word("v1", "a", 5.0, 5.9),
        Word("v1", "b", 4.5, 5.4),   # goes back only 0.5 s -- under limit
        Word("v1", "c", 6.0, 6.9),
    ]
    mapping: list[int | None] = [0, 1, 2]
    assert backward_jumps(mapping, words, limit_s=1.0) == 0


def test_backward_jumps_ignores_different_video():
    """A backward jump to a different video is not counted."""
    words = [
        Word("v1", "a", 5.0, 5.9),
        Word("v2", "b", 2.0, 2.9),   # different video -- ignored
        Word("v2", "c", 3.0, 3.9),
    ]
    mapping: list[int | None] = [0, 1, 2]
    assert backward_jumps(mapping, words) == 0


# ---------------------------------------------------------------------------
# start_s never goes below 0
# ---------------------------------------------------------------------------

def test_start_s_never_below_zero():
    """start_s is clamped to 0 even when the first word starts at 0.3 s."""
    words = [Word("v1", "a", 0.3, 1.0), Word("v1", "b", 1.0, 2.0)]
    mapping: list[int | None] = [0, 1]
    result = clip_bounds(range(0, 2), None, mapping, words)
    assert result is not None
    assert result["start_s"] == 0.0  # max(0, 0.3 - 0.7) = max(0, -0.4) = 0


# ---------------------------------------------------------------------------
# long_turn_start_found
# ---------------------------------------------------------------------------

def test_long_turn_start_found_true_when_matched():
    mapping: list[int | None] = [None, None, 2] + [None] * 60
    # span of 63 tokens; token index 2 (3rd of first 5) is matched
    assert long_turn_start_found(range(0, 63), mapping) is True


def test_long_turn_start_found_false_when_none():
    mapping: list[int | None] = [None] * 63
    assert long_turn_start_found(range(0, 63), mapping) is False


def test_long_turn_start_found_always_true_for_short_span():
    """Short spans (< 50 tokens) always return True regardless of mapping."""
    mapping: list[int | None] = [None] * 20
    assert long_turn_start_found(range(0, 20), mapping) is True


# ---------------------------------------------------------------------------
# word_times
# ---------------------------------------------------------------------------

def test_word_times_basic():
    words = _make_words(["a", "b", "c"], base=1.0)
    mapping: list[int | None] = [0, None, 2]
    result = word_times(range(0, 3), mapping, words)
    assert result[0] == pytest.approx(1.0)
    assert result[1] is None
    assert result[2] == pytest.approx(3.0)


def test_word_times_rounding():
    words = [Word("v1", "x", 1.2345, 2.0)]
    mapping: list[int | None] = [0]
    result = word_times(range(0, 1), mapping, words)
    assert result[0] == pytest.approx(1.23)
