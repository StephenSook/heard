"""Tests for top_meeting() in api/search.py."""

from __future__ import annotations

from api.search import top_meeting


def test_clear_winner():
    fused = [("c1", 0.5), ("c2", 0.3), ("c3", 0.1)]
    meeting_of = {"c1": "M1", "c2": "M2", "c3": "M1"}
    # M1 total = 0.6, M2 total = 0.3
    assert top_meeting(fused, meeting_of) == "M1"


def test_tie_broken_by_smaller_id():
    fused = [("c1", 0.4), ("c2", 0.4)]
    meeting_of = {"c1": "M2", "c2": "M1"}
    # M1 total = 0.4, M2 total = 0.4 -- tie, M1 < M2
    assert top_meeting(fused, meeting_of) == "M1"


def test_scores_spread_over_three_meetings():
    fused = [
        ("a1", 0.5),
        ("b1", 0.3),
        ("c1", 0.4),
        ("a2", 0.2),
        ("b2", 0.1),
    ]
    meeting_of = {"a1": "MA", "a2": "MA", "b1": "MB", "b2": "MB", "c1": "MC"}
    # MA = 0.7, MB = 0.4, MC = 0.4 -- MA wins outright
    assert top_meeting(fused, meeting_of) == "MA"


def test_empty_list():
    assert top_meeting([], {"c1": "M1"}) is None


def test_rank_meetings_orders_all_meetings_by_total_score():
    from api.search import rank_meetings
    fused = [("a", 0.5), ("b", 0.4), ("c", 0.3), ("d", 0.3)]
    meeting_of = {"a": "M2", "b": "M1", "c": "M1", "d": "M3"}
    assert rank_meetings(fused, meeting_of) == ["M1", "M2", "M3"]
    assert top_meeting(fused, meeting_of) == "M1"
    assert rank_meetings([], meeting_of) == []
