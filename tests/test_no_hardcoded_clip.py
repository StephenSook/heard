"""Guard: no answer is pre-wired in the product source.

The clips shown in the demo film must come from the index at run time, never from
code. This test fails if any of their YouTube video ids, or their start seconds,
appear in a tracked product source file under web/, api/, heard_mcp/, ios/ or
android/. Test files (*.test.*, and the native apps' test folders) are skipped:
they may use real numbers as fixtures.

One generated file is allowed to hold video ids: the iPhone app's citation list,
ios/HeardKit/Sources/HeardKit/MeetingSources.swift, which ios/scripts/gen-sources.py
writes from data/meetings.csv (App Review 1.4.1 asked for links to every source).
It lists every one of the 29 FDA meetings and all of their videos, never a chosen
clip, and has no start seconds. The exemption holds only while the file is byte for
byte what the generator writes; a hand edit that picks out film clips fails here.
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

GENERATED_CITATIONS = "ios/HeardKit/Sources/HeardKit/MeetingSources.swift"


def citations_match_generator() -> bool:
    return subprocess.run(
        ["python3", "-I", "ios/scripts/gen-sources.py", "--check"], cwd=ROOT
    ).returncode == 0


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
    exempt = citations_match_generator()
    for f in product_files():
        if exempt and f.relative_to(ROOT).as_posix() == GENERATED_CITATIONS:
            # Every meeting video, generated from data/meetings.csv: a citation list,
            # not a pre-wired answer. Start seconds are still checked below.
            text = f.read_text(errors="replace")
            for s in FILM_START_SECONDS:
                assert not re.search(r"(?<![\d.])" + s + r"(?![\d])", text), f"{GENERATED_CITATIONS} holds a film start second"
            continue
        for n, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{f.relative_to(ROOT)}:{n}: {line.strip()[:80]}")
    assert hits == [], "film clip pre-wired in product source:\n" + "\n".join(hits)


def test_pattern_catches_a_planted_id(tmp_path):
    # Positive control: the same pattern must fire on a planted line.
    pattern = re.compile("|".join(re.escape(v) for v in FILM_VIDEO_IDS))
    assert pattern.search('const id = "FxAFav7Ohc4";')
    assert not pattern.search('const id = "abc";')


def test_generated_citations_list_every_meeting_video():
    # The exemption above only covers a full, generated list of every meeting video.
    import csv
    assert citations_match_generator(), "MeetingSources.swift is stale or hand-edited; run ios/scripts/gen-sources.py"
    text = (ROOT / GENERATED_CITATIONS).read_text()
    rows = list(csv.DictReader(open(ROOT / "data/meetings.csv", newline="")))
    all_ids = [v for r in rows for v in r["video_ids"].split()]
    assert len(all_ids) == 67
    assert all(f'"{v}"' in text for v in all_ids)
    assert text.count("MeetingSource(") == len(rows) == 29


def test_exemption_fails_on_a_hand_edited_citations_file(tmp_path, monkeypatch):
    # Positive control: a changed file no longer matches the generator, so no exemption.
    path = ROOT / GENERATED_CITATIONS
    original = path.read_text()
    try:
        path.write_text(original + "// planted FxAFav7Ohc4\n")
        assert not citations_match_generator()
    finally:
        path.write_text(original)
    assert citations_match_generator()
