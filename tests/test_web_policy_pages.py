"""Tests for web/app/privacy/page.tsx and web/app/support/page.tsx."""
import re
import pathlib

REPO = pathlib.Path(__file__).parent.parent
PRIVACY = REPO / "web" / "app" / "privacy" / "page.tsx"
SUPPORT = REPO / "web" / "app" / "support" / "page.tsx"


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def test_support_page_exists():
    assert SUPPORT.exists(), "web/app/support/page.tsx does not exist"


def test_support_contains_tel_988():
    assert "tel:988" in _read(SUPPORT)


def test_support_contains_tel_911():
    assert "tel:911" in _read(SUPPORT)


def test_support_contains_issues_new_choose():
    assert "issues/new/choose" in _read(SUPPORT)


def test_support_contains_href_privacy():
    assert 'href="/privacy"' in _read(SUPPORT)


def test_support_contains_not_medical_advice():
    assert "Not medical advice" in _read(SUPPORT)


def test_support_contains_not_affiliated():
    assert "Not affiliated with or endorsed by FDA." in _read(SUPPORT)


def test_privacy_contains_withdraw_consent():
    assert "Withdraw consent" in _read(PRIVACY)


def test_privacy_contains_nothing_to_delete():
    # B73: the page now says the Reduce effects choice is saved on the device,
    # so the wording became "nothing else to delete".
    assert re.search(r"nothing (else )?to delete", _read(PRIVACY))


def test_privacy_contains_issues_new_choose():
    assert "issues/new/choose" in _read(PRIVACY)


def test_privacy_contains_href_support():
    assert 'href="/support"' in _read(PRIVACY)


def test_privacy_names_both_apps_for_removal():
    assert "in the iPhone or Android app" in _read(PRIVACY)


def test_support_ascii_only():
    text = _read(SUPPORT)
    bad = [ch for ch in text if ord(ch) > 127]
    assert bad == [], f"Non-ASCII chars in support page: {bad[:5]}"


def test_privacy_ascii_only():
    text = _read(PRIVACY)
    bad = [ch for ch in text if ord(ch) > 127]
    assert bad == [], f"Non-ASCII chars in privacy page: {bad[:5]}"
