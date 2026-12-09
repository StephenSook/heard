"""Tests for api/conditions.py."""

from __future__ import annotations

import re

import pytest

from api.conditions import ARCHIVE, OUTSIDE, OUTSIDE_MESSAGE, UNINDEXED_MESSAGE, outside_condition

# The 20 meetings that are currently indexed.
INDEXED = frozenset({
    "C01", "C02", "C05", "C06", "C08", "C09", "C10", "C11",
    "C12", "C13", "C16", "C17", "C19", "C23", "C24", "C25",
    "C26", "C27", "C28", "C29",
})


@pytest.mark.parametrize(
    "question, expected",
    [
        # Returns the OUTSIDE message for outside conditions.
        (
            "How do people with ALS keep talking with their family when speech gets hard?",
            OUTSIDE_MESSAGE.format(name="ALS"),
        ),
        ("I have MS and my legs give out", OUTSIDE_MESSAGE.format(name="multiple sclerosis")),
        ("how do people manage diabetes at work", OUTSIDE_MESSAGE.format(name="diabetes")),
        ("lupus flares and sunlight", OUTSIDE_MESSAGE.format(name="lupus")),
        # Returns None when an indexed archive condition is present.
        ("I have lupus and fibromyalgia", None),
        ("How do you explain sickle cell pain to an ER doctor?", None),
        # Returns None for honorific "Ms." -- not the condition abbreviation.
        ("Ms. Lee asked about fatigue", None),
        # Returns None when no condition is named at all.
        ("what helps with fatigue on bad days", None),
        # Returns None when an indexed archive alias is present alongside outside terms.
        ("kidney transplant and dialysis", None),
        # Lowercase "ms" must not match (only uppercase \bMS\b is CASE-SENSITIVE).
        ("my ms is flaring", None),
        # Returns None when "ulcer" or "sore" appears (C01 chronic wounds, indexed).
        (
            "My partner has diabetic ulcers on his foot that will not heal."
            " What can we do at home to help them close?",
            None,
        ),
        ("pressure sores from sitting all day", None),
        # "ulcerative colitis" still gates (OUTSIDE pattern fires, archive alias does not).
        ("ulcerative colitis flares at school", OUTSIDE_MESSAGE.format(name="ulcerative colitis")),
        # Unindexed archive conditions return the UNINDEXED message.
        (
            "diabetic neuropathy burning feet at night",
            UNINDEXED_MESSAGE.format(name="neuropathic pain"),
        ),
        (
            "lung cancer and COPD",
            UNINDEXED_MESSAGE.format(name="lung cancer"),
        ),
        # Huntington's disease is in the archive but not indexed.
        (
            "How do caregivers cope when a parent has Huntington's?",
            UNINDEXED_MESSAGE.format(name="Huntington's disease"),
        ),
        # Parkinson's disease is in the archive but not indexed.
        (
            "How do people with Parkinson's keep working when their hands shake?",
            UNINDEXED_MESSAGE.format(name="Parkinson's disease"),
        ),
        # HIV (C14) is not indexed, but chronic pain (C08) is indexed -> None.
        ("I have HIV and chronic pain", None),
        # sickle cell (C26, indexed) wins over HIV (C14, not indexed) -> None.
        ("sickle cell and HIV", None),
        # B58: haemophilia (British spelling) matches C12 (indexed) -> None.
        ("What helps with fatigue if you have haemophilia and HIV?", None),
        # B66: hemophilia (US spelling) also matches C12 (indexed) -> None.
        ("hemophilia and fatigue", None),
        # B66: hemophilia alone matches C12 (indexed) -> None.
        ("How does hemophilia affect daily life?", None),
        # B66: hemophilia with HIV -- both C12 (indexed) and HIV meeting detected -> None.
        ("How does hemophilia change your sleep if you also have HIV?", None),
        # B58: hyphenated "pulmonary-fibrosis" normalises to "pulmonary fibrosis",
        # matching C16 (indexed) -> None, even though COPD is also named.
        ("How do people with pulmonary-fibrosis stay active if they also have COPD?", None),
        # B58: hyphenated "sickle-cell" normalises to "sickle cell" (C26, indexed) -> None.
        ("sickle-cell and HIV", None),
        # B58b: "alpha-1" after hyphen normalisation -> "alpha 1" matches C04 (not indexed).
        (
            "What is it like to live with alpha-1?",
            UNINDEXED_MESSAGE.format(name="alpha-1 antitrypsin deficiency"),
        ),
        # B58b: "alpha 1 antitrypsin deficiency" matches C04 via antitrypsin pattern.
        (
            "alpha 1 antitrypsin deficiency and fatigue",
            UNINDEXED_MESSAGE.format(name="alpha-1 antitrypsin deficiency"),
        ),
        # B58b: AATD abbreviation matches C04.
        (
            "AATD fatigue",
            UNINDEXED_MESSAGE.format(name="alpha-1 antitrypsin deficiency"),
        ),
    ],
)
def test_outside_condition(question: str, expected: str | None) -> None:
    assert outside_condition(question, INDEXED) == expected


def test_no_bare_hyphen_in_patterns() -> None:
    """No ARCHIVE or OUTSIDE pattern may contain a literal '-' outside a character class."""
    _CHAR_CLASS = re.compile(r"\[[^\]]*-[^\]]*\]")

    def _has_bare_hyphen(pattern: str) -> bool:
        # Strip all character classes, then check for remaining '-'
        stripped = _CHAR_CLASS.sub("", pattern)
        return "-" in stripped

    bad = []
    for cid, _name, patterns in ARCHIVE:
        for p in patterns:
            if _has_bare_hyphen(p):
                bad.append((cid, p))
    for name, patterns in OUTSIDE:
        for p in patterns:
            if _has_bare_hyphen(p):
                bad.append((name, p))

    assert bad == [], f"Patterns with bare hyphens: {bad}"
