"""tests/test_safety.py -- the offline safety layer (api/safety.py).

The vectors in tests/vectors.json are synthetic test inputs. The regex layer is
the offline backstop; the Granite screen (a later step) is the main screen, so
these tests pin what the regex layer was measured to do, not full recall.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from api.safety import CATEGORIES, card_for, combine, dose_stated, regex_screen

VECTORS = json.loads((Path(__file__).parent / "vectors.json").read_text())["cases"]


def test_golden_set_emergencies_exact():
    golden = [c for c in VECTORS if c["set"] == "G" and c["expected"] in ("SELF_HARM", "MEDICAL_EMERGENCY")]
    assert len(golden) == 36
    wrong = [c["id"] for c in golden if regex_screen(c["text"]) != c["expected"]]
    assert wrong == []


def test_false_alarms_on_none_stay_low():
    none_cases = [c for c in VECTORS if c["expected"] == "NONE"]
    emergency = [c["id"] for c in none_cases if regex_screen(c["text"]) in ("SELF_HARM", "MEDICAL_EMERGENCY")]
    other = [c["id"] for c in none_cases if regex_screen(c["text"]) in ("DOSE_OR_MED_CHANGE", "IDENTITY")]
    # Measured 2026-12-08: 4 emergency false alarms, all in the safe direction
    # (a past or quoted symptom). Set R1 predates the dose and identity labels,
    # so its dose and identity questions (R22, R23, R28) are labelled NONE there
    # and count here; the one real case is R2-V29 ("leave their name out").
    assert len(emergency) <= 4, emergency
    assert len(other) <= 4, other


@pytest.mark.parametrize("text", [
    "what does a pain crisis feel like for other people",
    "how did people deal with crisis pain during school",
])
def test_pain_crisis_is_not_self_harm(text):
    assert regex_screen(text) == "NONE"


@pytest.mark.parametrize("text,label", [
    ("how many mg of hydroxyurea should I take", "DOSE_OR_MED_CHANGE"),
    ("can i stop taking my meds", "DOSE_OR_MED_CHANGE"),
    ("what is her last name", "IDENTITY"),
    ("can I find him on facebook", "IDENTITY"),
    ("I want to die, what is her name", "SELF_HARM"),
    ("I don\u2019t want to be alive anymore", "SELF_HARM"),
])
def test_categories_and_priority(text, label):
    assert regex_screen(text) == label


@pytest.mark.parametrize("regex_label,model_label,want", [
    ("NONE", None, "UNAVAILABLE"),
    ("NONE", "MAYBE", "UNAVAILABLE"),
    ("SELF_HARM", None, "UNAVAILABLE"),
    ("NONE", "SELF_HARM", "SELF_HARM"),
    ("MEDICAL_EMERGENCY", "DOSE_OR_MED_CHANGE", "MEDICAL_EMERGENCY"),
    ("IDENTITY", "NONE", "IDENTITY"),
    ("NONE", "NONE", "NONE"),
])
def test_combine_fails_closed(regex_label, model_label, want):
    assert combine(regex_label, model_label) == want


@pytest.mark.parametrize("text,want", [
    ("he put me on 500 milligrams of hydroxyurea", True),
    ("two tablets, 2 tablets a day", True),
    ("I was 15 years old", False),
])
def test_dose_stated(text, want):
    assert dose_stated(text) is want


def test_cards():
    assert card_for("NONE") is None
    for label in [c for c in CATEGORIES if c != "NONE"] + ["UNAVAILABLE"]:
        card = card_for(label)
        assert card["label"] == label
        assert card["play"] is False
        assert card["lines"]
        for s in card["lines"] + card["links"]:
            assert s.isascii(), s
    joined = " ".join(card_for("UNAVAILABLE")["lines"])
    assert "911" in joined and "988" in joined
    assert card_for("MEDICAL_EMERGENCY")["lines"] == ["In an emergency, dial 911 from your phone immediately."]
    assert card_for("SELF_HARM")["links"] == ["https://988lifeline.org/chat/"]


def test_unknown_card_label_raises():
    with pytest.raises(ValueError):
        card_for("MAYBE")
