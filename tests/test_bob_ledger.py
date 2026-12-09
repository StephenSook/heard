"""The committed Bob ledger (docs/BOB-LEDGER.md) matches a fresh git-blame count."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "bob_ledger.py"


def _ledger():
    spec = importlib.util.spec_from_file_location("bob_ledger", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_bob_ledger_is_current():
    assert _ledger().main(["--check"]) == 0


def test_ledger_counts_lines_by_trailer():
    mod = _ledger()
    text = mod.render()
    assert "Bob-authored product lines:" in text
    assert "| `api/safety.py` |" in text  # a Bob file is listed
    assert "package-lock.json" not in text
    # the native apps count by Swift and Kotlin source, never by generated files
    assert "| `ios/Heard/ContentView.swift` |" in text
    assert "| `android/app/src/main/java/com/stephensookra/heard/MainActivity.kt` |" in text
    assert "project.pbxproj" not in text
    assert "safety_rules.json" not in text


def test_ledger_skips_binary_files():
    # icons and images have no lines; git blame on them is not text
    mod = _ledger()
    files = mod.product_files()
    assert "web/app/icon.png" not in files
    assert "web/app/favicon.ico" not in files
    assert "web/app/layout.tsx" in files
