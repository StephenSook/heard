"""Tests for api/conditions.py."""

from __future__ import annotations

import pytest

from api.conditions import outside_condition


@pytest.mark.parametrize(
    "question, expected",
    [
        # Returns the display name for outside conditions.
        (
            "How do people with ALS keep talking with their family when speech gets hard?",
            "ALS",
        ),
        ("I have MS and my legs give out", "multiple sclerosis"),
        ("how do people manage diabetes at work", "diabetes"),
        ("lupus flares and sunlight", "lupus"),
        # Returns None when an archive alias is present (covered condition).
        ("I have lupus and fibromyalgia", None),
        ("diabetic neuropathy burning feet at night", None),
        ("How do you explain sickle cell pain to an ER doctor?", None),
        # Returns None for honorific "Ms." -- not the condition abbreviation.
        ("Ms. Lee asked about fatigue", None),
        # Returns None when no condition is named at all.
        ("what helps with fatigue on bad days", None),
        # Returns None when an archive alias is present alongside outside terms.
        ("kidney transplant and dialysis", None),
        ("lung cancer and COPD", None),
        # Lowercase "ms" must not match (only uppercase \bMS\b is CASE-SENSITIVE).
        ("my ms is flaring", None),
    ],
)
def test_outside_condition(question: str, expected: str | None) -> None:
    assert outside_condition(question) == expected
