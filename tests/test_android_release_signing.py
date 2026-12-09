"""Tests for Android release signing configuration (B45).

Verifies that:
- build.gradle.kts reads keystore credentials from environment variables only
- No literal secret values are written into any file
- Key material file types are listed in .gitignore
- No key material files are tracked by git
"""
import re
import subprocess
from pathlib import Path

GRADLE_KTS = Path("android/app/build.gradle.kts")
GITIGNORE = Path("android/.gitignore")


def _gradle_text() -> str:
    return GRADLE_KTS.read_text()


def _gitignore_text() -> str:
    return GITIGNORE.read_text()


def test_gradle_reads_ks_path_from_env():
    assert 'System.getenv("HEARD_KS_PATH")' in _gradle_text()


def test_gradle_reads_ks_password_from_env():
    assert 'System.getenv("HEARD_KS_PASSWORD")' in _gradle_text()


def test_gradle_reads_ks_alias_from_env():
    assert 'System.getenv("HEARD_KS_ALIAS")' in _gradle_text()


def test_gradle_no_literal_store_password():
    # storePassword must not be assigned from a string literal
    assert not re.search(r'storePassword\s*=\s*"', _gradle_text())


def test_gradle_no_literal_key_password():
    # keyPassword must not be assigned from a string literal
    assert not re.search(r'keyPassword\s*=\s*"', _gradle_text())


def test_gitignore_lists_jks():
    assert "*.jks" in _gitignore_text()


def test_gitignore_lists_keystore():
    assert "*.keystore" in _gitignore_text()


def test_no_key_material_tracked_by_git():
    result = subprocess.run(
        ["git", "ls-files"],
        capture_output=True,
        text=True,
        check=True,
    )
    tracked = result.stdout.splitlines()
    bad = [
        f for f in tracked
        if f.endswith((".jks", ".keystore", ".p12", ".pem"))
    ]
    assert bad == [], f"Key material files tracked by git: {bad}"
