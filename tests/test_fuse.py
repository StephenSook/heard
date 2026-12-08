"""Tests for pipeline/fuse.py RRF implementation."""

import pytest

from pipeline.fuse import rrf


def test_two_rankings_with_overlap():
    # ranking 0: ["a", "b", "c"], ranking 1: ["b", "d"]
    # a: 1/(60+1) = 1/61
    # b: 1/(60+2) + 1/(60+1) = 1/62 + 1/61
    # c: 1/(60+3) = 1/63
    # d: 1/(60+2) = 1/62
    result = rrf([["a", "b", "c"], ["b", "d"]])
    scores = dict(result)

    assert abs(scores["a"] - 1 / 61) < 1e-12
    assert abs(scores["b"] - (1 / 62 + 1 / 61)) < 1e-12
    assert abs(scores["c"] - 1 / 63) < 1e-12
    assert abs(scores["d"] - 1 / 62) < 1e-12

    # b has highest score
    assert result[0][0] == "b"
    # a (1/61) > d (1/62) > c (1/63)
    assert result[1][0] == "a"
    assert result[2][0] == "d"
    assert result[3][0] == "c"


def test_tie_broken_by_first_appearance():
    # ranking 0: ["x"], ranking 1: ["y"]
    # x: 1/(60+1) = 1/61
    # y: 1/(60+1) = 1/61  (same score)
    # x appears first (ranking 0), so x comes before y
    result = rrf([["x"], ["y"]])
    scores = dict(result)

    assert abs(scores["x"] - 1 / 61) < 1e-12
    assert abs(scores["y"] - 1 / 61) < 1e-12
    assert result[0][0] == "x"
    assert result[1][0] == "y"


def test_repeated_id_inside_one_ranking():
    # "a" appears twice in ranking 0; only first position (rank 1) counts
    # a: 1/(60+1) = 1/61  (not 1/61 + 1/62)
    result = rrf([["a", "b", "a"]])
    scores = dict(result)

    assert abs(scores["a"] - 1 / 61) < 1e-12
    assert abs(scores["b"] - 1 / 62) < 1e-12
    assert len(result) == 2


def test_empty_input():
    assert rrf([]) == []


def test_empty_rankings():
    # All rankings are empty lists
    assert rrf([[], []]) == []


def test_k_zero_raises():
    with pytest.raises(ValueError):
        rrf([["a"]], k=0)


def test_k_negative_raises():
    with pytest.raises(ValueError):
        rrf([["a"]], k=-1)
