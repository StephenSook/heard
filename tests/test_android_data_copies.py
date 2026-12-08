"""Verify that the Android data copies are byte-equal to their sources."""
import pathlib

ROOT = pathlib.Path(__file__).parent.parent


def test_safety_rules_copy():
    src = ROOT / "data" / "safety_rules.json"
    dst = ROOT / "android" / "app" / "src" / "main" / "assets" / "safety_rules.json"
    assert dst.exists(), f"missing: {dst}"
    assert src.read_bytes() == dst.read_bytes(), "safety_rules.json copy differs from source"


def test_regex_labels_copy():
    src = (
        ROOT
        / "ios"
        / "HeardKit"
        / "Tests"
        / "HeardKitTests"
        / "Resources"
        / "regex_labels.json"
    )
    dst = ROOT / "android" / "app" / "src" / "androidTest" / "assets" / "regex_labels.json"
    assert dst.exists(), f"missing: {dst}"
    assert src.read_bytes() == dst.read_bytes(), "regex_labels.json copy differs from source"
