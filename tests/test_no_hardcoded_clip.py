"""Guard: no answer is pre-wired in the product source.

The clips shown in the demo film must come from the index at run time, never from
code. This test fails if any of their YouTube video ids, or their start seconds,
appear in a tracked product source file under web/, api/, heard_mcp/, ios/ or
android/. Test files (*.test.*, and the native apps' test folders) are skipped:
they may use real numbers as fixtures.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRODUCT_DIRS = ("web", "api", "heard_mcp", "ios", "android")
SOURCE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".json", ".css", ".swift", ".kt", ".kts"}
NATIVE_TEST_DIRS = {"Tests", "test", "androidTest", "build"}

# Video ids and start seconds of the clips the film shows (data/index is the only
# place these may live).
FILM_VIDEO_IDS = ("FxAFav7Ohc4", "sHAy39vpMe4", "C_Dkdjkx0SU")
FILM_START_SECONDS = ("7136", "13440", "5799")


def product_files():
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", *PRODUCT_DIRS],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split()
    files = []
    for rel in out:
        p = ROOT / rel
        if p.suffix not in SOURCE_SUFFIXES or ".test." in p.name or not p.is_file():
            continue
        if "node_modules" in p.parts or ".next" in p.parts:
            continue
        if p.parts[len(ROOT.parts)] in ("ios", "android") and NATIVE_TEST_DIRS & set(p.parts):
            continue
        files.append(p)
    return files


def test_guard_walks_real_product_files():
    files = product_files()
    # Floor: the guard must actually see the page, the API, the MCP server and
    # both native apps.
    names = {f.name for f in files}
    assert {"page.tsx", "ask.py", "app.py", "ContentView.swift", "MainActivity.kt"} <= names
    assert len(files) >= 30


def test_film_clips_are_not_hard_coded():
    pattern = re.compile(
        "|".join(re.escape(v) for v in FILM_VIDEO_IDS)
        + "|"
        + "|".join(r"(?<![\d.])" + s + r"(?![\d])" for s in FILM_START_SECONDS)
    )
    hits = []
    for f in product_files():
        for n, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{f.relative_to(ROOT)}:{n}: {line.strip()[:80]}")
    assert hits == [], "film clip pre-wired in product source:\n" + "\n".join(hits)


def test_pattern_catches_a_planted_id(tmp_path):
    # Positive control: the same pattern must fire on a planted line.
    pattern = re.compile("|".join(re.escape(v) for v in FILM_VIDEO_IDS))
    assert pattern.search('const id = "FxAFav7Ohc4";')
    assert not pattern.search('const id = "abc";')
