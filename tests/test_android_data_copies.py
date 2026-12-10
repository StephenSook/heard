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


def test_outage_heading_matches_the_web():
    """The phone shows the same sentence as the web above an UNAVAILABLE card."""
    import re

    web = (ROOT / "web" / "lib" / "outage.mjs").read_text()
    kt = (ROOT / "android" / "app" / "src" / "main" / "java" / "com" / "stephensookra" / "heard" / "Outage.kt").read_text()
    web_text = re.search(r'OUTAGE_HEADING =\s*"([^"]+)"', web).group(1)
    kt_text = re.search(r'OUTAGE_HEADING =\s*"([^"]+)"', kt).group(1)
    assert kt_text == web_text
