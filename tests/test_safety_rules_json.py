"""Tests for data/safety_rules.json and scripts/export_safety_rules."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

RULES_PATH = Path("data/safety_rules.json")
VECTORS_PATH = Path("tests/vectors.json")


def _load_rules() -> dict:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def _ref_screen(text: str, rules: dict) -> str:
    """Minimal reference screen that uses only data/safety_rules.json."""
    normalised = text.lower()
    for pair in rules["normalise"]["replace"]:
        normalised = normalised.replace(pair[0], pair[1])
    for category in rules["order"]:
        for pattern in rules["patterns"][category]:
            if re.search(pattern, normalised):
                return category
    return "NONE"


# ---------------------------------------------------------------------------
# (a) --check exits 0
# ---------------------------------------------------------------------------

def test_check_flag_exits_zero():
    result = subprocess.run(
        [sys.executable, "-m", "scripts.export_safety_rules", "--check"],
        capture_output=True,
    )
    assert result.returncode == 0, result.stdout.decode() + result.stderr.decode()


# ---------------------------------------------------------------------------
# (b) reference screen matches api.safety.regex_screen for all vectors
# ---------------------------------------------------------------------------

def test_vectors_match_regex_screen():
    from api.safety import regex_screen

    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    rules = _load_rules()

    expected_count = vectors["count"]
    cases = vectors["cases"]

    assert len(cases) == expected_count, (
        f"vectors.json has {len(cases)} cases but 'count' says {expected_count}"
    )

    mismatches = []
    for case in cases:
        text = case["text"]
        ref = _ref_screen(text, rules)
        api_result = regex_screen(text)
        if ref != api_result:
            mismatches.append(
                f"{case['id']}: ref={ref!r} api={api_result!r} text={text!r}"
            )

    assert not mismatches, "Reference screen disagreed with api.safety.regex_screen:\n" + "\n".join(mismatches)


# ---------------------------------------------------------------------------
# (c) cards in JSON match card_for(label)
# ---------------------------------------------------------------------------

def test_cards_match_card_for():
    from api.safety import card_for

    rules = _load_rules()
    cards = rules["cards"]

    labels = list(rules["order"]) + ["UNAVAILABLE"]
    for label in labels:
        assert label in cards, f"Missing card for {label!r}"
        expected = card_for(label)
        assert cards[label]["lines"] == expected["lines"], (
            f"Card lines mismatch for {label!r}"
        )
        assert cards[label]["links"] == expected["links"], (
            f"Card links mismatch for {label!r}"
        )
