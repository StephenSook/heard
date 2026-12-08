"""Tests that the iOS data copies are consistent with the Python sources."""
import json
import pathlib

REPO = pathlib.Path(__file__).parent.parent
BUNDLED_SAFETY = REPO / "ios/HeardKit/Sources/HeardKit/Resources/safety_rules.json"
BUNDLED_LABELS = REPO / "ios/HeardKit/Tests/HeardKitTests/Resources/regex_labels.json"
SOURCE_SAFETY = REPO / "data/safety_rules.json"
VECTORS = REPO / "tests/vectors.json"


def test_bundled_safety_rules_byte_equal():
    assert BUNDLED_SAFETY.read_bytes() == SOURCE_SAFETY.read_bytes(), (
        "ios bundled safety_rules.json differs from data/safety_rules.json"
    )


def test_regex_labels_count_matches_vectors():
    vectors = json.loads(VECTORS.read_text())
    cases = vectors["cases"]
    labels = json.loads(BUNDLED_LABELS.read_text())
    assert len(labels) == len(cases), (
        f"regex_labels.json has {len(labels)} entries but vectors.json has {len(cases)} cases"
    )


def test_regex_labels_match_python_screen():
    from api.safety import regex_screen

    labels = json.loads(BUNDLED_LABELS.read_text())
    for entry in labels:
        expected = regex_screen(entry["text"])
        assert entry["label"] == expected, (
            f"label mismatch for text={entry['text']!r}: "
            f"file={entry['label']!r} python={expected!r}"
        )
