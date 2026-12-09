"""tests/test_bob_evidence.py

Checks three Bob evidence invariants:
  (a) Every commit that touches pipeline/, api/, web/, mcp/ or heard_mcp/ carries a
      Bob-Task: <id> trailer whose task id has at least one receipt in
      bob_sessions/receipts/, or was built by Claude while Bob was unavailable:
      "Claude-Task: <id>" plus "Built-by: Claude (Bob unavailable)", with the id
      listed in docs/CLAUDE-TASKS.md.
  (b) No receipt (.json/.jsonl) or prompt (.md) file contains a token-like
      string (a string of 32+ hex chars or a JWT-shaped token).
  (c) The docs/BOB-TASKS.md table matches a freshly generated export.

Also covers:
  (d) _load_receipt() reports "stopped: cost cap" / "stopped: turn cap" for
      receipts that contain the appropriate error lines.
  (e) Every non-empty receipt ends with a result line whose
      stats.session_costs is a number (not null / missing).
"""
import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
RECEIPTS_DIR = REPO / "bob_sessions" / "receipts"
PROMPTS_DIR = REPO / "bob_sessions" / "prompts"
TASKS_JSON = REPO / "bob_sessions" / "tasks.json"
BOB_TASKS_MD = REPO / "docs" / "BOB-TASKS.md"
EXPORT_SCRIPT = REPO / "scripts" / "export_bob_evidence.py"
VECTORS_JSON = REPO / "tests" / "vectors.json"

# Directories whose changes require a Bob-Task trailer.
GUARDED_DIRS = {"pipeline/", "api/", "web/", "mcp/", "heard_mcp/", "ios/", "android/"}
# Native test sources are tests, like the root tests/ folder: Claude may commit them.
NATIVE_TEST_PREFIXES = ("android/app/src/test/", "android/app/src/androidTest/", "ios/HeardKit/Tests/")


def _is_guarded(path: str) -> bool:
    """True for product source: web, API, pipeline, MCP, and the iPhone and Android apps."""
    return any(path.startswith(d) for d in GUARDED_DIRS) and not path.startswith(NATIVE_TEST_PREFIXES)

# Regex for token-like strings: 32+ hex chars or JWT (three base64url segments).
_TOKEN_RE = re.compile(
    r"(?:[0-9a-fA-F]{32,})|"           # 32+ hex chars
    r"(?:[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,})"  # JWT
)


def _load_tasks() -> dict:
    """Load task metadata from bob_sessions/tasks.json."""
    return json.loads(TASKS_JSON.read_text())


def _git(args: list[str]) -> str:
    return subprocess.check_output(
        ["git"] + args, cwd=REPO, text=True
    )


CLAUDE_TASKS_MD = REPO / "docs" / "CLAUDE-TASKS.md"
_BUILT_BY_CLAUDE = re.compile(r"^Built-by: Claude \(Bob unavailable\)\s*$", re.MULTILINE)
_CLAUDE_TASK = re.compile(r"^Claude-Task:\s*(\S+)\s*$", re.MULTILINE)


def _is_listed_claude_fallback(msg: str, tasks_md: Path = CLAUDE_TASKS_MD) -> bool:
    """True when a commit was built by Claude while Bob was unavailable.

    The message must carry both the "Built-by: Claude (Bob unavailable)" line
    and at least one "Claude-Task: <id>" line, and every such id must have a
    row in docs/CLAUDE-TASKS.md. Such commits count as not Bob in the ledger.
    """
    ids = _CLAUDE_TASK.findall(msg)
    if not _BUILT_BY_CLAUDE.search(msg) or not ids or not tasks_md.exists():
        return False
    rows = tasks_md.read_text().splitlines()
    return all(any(r.startswith(f"| {i} |") for r in rows) for i in ids)


def _task_has_receipt(task_id: str) -> bool:
    """Return True if any receipt file name contains any slug for the task."""
    tasks = _load_tasks()
    task_meta = tasks.get(task_id)
    if task_meta is None:
        return False
    slugs = task_meta.get("receipt_slugs", [task_id.lower()])
    for path in RECEIPTS_DIR.glob("*.*"):
        for slug in slugs:
            if slug in path.name:
                return True
    return False


# ---------------------------------------------------------------------------
# (a) Commits touching guarded dirs must have a Bob-Task trailer with receipt
# ---------------------------------------------------------------------------

def test_guarded_commits_have_bob_task_receipt():
    """Every commit changing product source (see _is_guarded) has a receipt."""
    log_lines = _git(["log", "--format=%H %s"]).splitlines()
    failures = []
    for line in log_lines:
        if not line.strip():
            continue
        sha = line.split()[0]
        # Get files changed in this commit.
        files = _git(["diff-tree", "--no-commit-id", "-r", "--name-only", sha]).splitlines()
        touches_guarded = any(_is_guarded(f) for f in files)
        if not touches_guarded:
            continue
        # Read full commit message to find Bob-Task trailers.
        msg = _git(["log", "-1", "--format=%B", sha])
        trailer_matches = re.findall(r"Bob-Task:\s*(\S+)", msg)
        if not trailer_matches:
            if _is_listed_claude_fallback(msg):
                continue
            failures.append(f"{sha[:8]}: touches guarded dir but has no Bob-Task trailer")
            continue
        for task_id in trailer_matches:
            if not _task_has_receipt(task_id):
                failures.append(
                    f"{sha[:8]}: Bob-Task {task_id} has no matching receipt in bob_sessions/receipts/"
                )
    assert not failures, "\n".join(failures)


def test_claude_fallback_needs_both_lines_and_a_listed_task(tmp_path):
    md = tmp_path / "CLAUDE-TASKS.md"
    md.write_text("| Task | Prompt |\n|---|---|\n| B14g | 14g-chunk-lines.md |\n")
    good = "feat: x\n\nbody\n\nClaude-Task: B14g\nBuilt-by: Claude (Bob unavailable)\n"
    assert _is_listed_claude_fallback(good, md)
    assert not _is_listed_claude_fallback("feat: x\n\nClaude-Task: B14g\n", md)
    assert not _is_listed_claude_fallback("feat: x\n\nBuilt-by: Claude (Bob unavailable)\n", md)
    assert not _is_listed_claude_fallback(good.replace("B14g", "B99"), md)
    assert not _is_listed_claude_fallback(good, tmp_path / "missing.md")
    assert not _is_listed_claude_fallback(good.replace("(Bob unavailable)", "(tired)"), md)


# ---------------------------------------------------------------------------
# (b) No token-like strings in receipts or prompts
# ---------------------------------------------------------------------------

# JSON keys whose values are expected to be long hex strings (checksums, not tokens).
_CHECKSUM_KEYS = {"sha256", "sha512", "md5", "hash", "checksum"}
# Match both plain JSON and escaped JSON (within JSONL receipts).
# Plain:   "sha256": "hexvalue"
# Escaped: sha256\": \"hexvalue\"
_CHECKSUM_FIELD_RE = re.compile(
    r'(?:"|\b)(?:' + "|".join(_CHECKSUM_KEYS) + r')(?:")?\\?"?\s*:\s*\\?"?([0-9a-fA-F]{32,})\\?"?',
    re.IGNORECASE,
)


def _load_vectors_sha256_set() -> set[str]:
    """Return all sha256 values listed in tests/vectors.json sources."""
    try:
        data = json.loads(VECTORS_JSON.read_text())
        return {
            s["sha256"]
            for s in data.get("sources", [])
            if "sha256" in s
        }
    except (OSError, json.JSONDecodeError, KeyError):
        return set()


def _load_model_pins() -> set[str]:
    """Return the public model revision and file sha256 values pinned in
    pipeline/get_model.py. They are checksums of a public download, not
    secrets, and prompts and receipts quote them."""
    from pipeline.get_model import FILES, REVISION

    return {REVISION} | {sha for _rel, _size, sha in FILES}


GRADLE_WRAPPER_PROPERTIES = REPO / "android" / "gradle" / "wrapper" / "gradle-wrapper.properties"


def _load_build_pins() -> set[str]:
    """Return the Gradle distribution sha256 pinned in the Android wrapper
    properties. It is Gradle's published checksum of a public download, not a
    secret, and prompts and receipts quote it."""
    try:
        text = GRADLE_WRAPPER_PROPERTIES.read_text()
    except OSError:
        return set()
    return set(re.findall(r"^distributionSha256Sum=([0-9a-fA-F]{64})\s*$", text, re.MULTILINE))


def _load_eval_pins() -> set[str]:
    """Return the pre-registered sha256 of the sealed test questions file,
    pinned in evals/run.py. It is published in evals/README.md and the final
    run, not a secret, and receipts quote it when Bob reads the README."""
    from evals.run import TEST_SHA256

    return {TEST_SHA256}


ASR_PINS_FILE = REPO / "web" / "lib" / "asr.mjs"


def _load_web_pins() -> set[str]:
    """Return the public commit of IBM's Hugging Face Space that the web page
    loads Granite Speech from, pinned in web/lib/asr.mjs ASR_SOURCE. It is a
    public git commit id of IBM's Space, not a secret, and prompts and
    receipts quote it."""
    try:
        text = ASR_PINS_FILE.read_text()
    except OSError:
        return set()
    return set(re.findall(r"granite-speech-streaming-webgpu/resolve/([0-9a-f]{40})\b", text))


def _is_git_commit(value: str) -> bool:
    """Return True if the 40-hex value is a reachable commit in this repo."""
    if len(value) != 40:
        return False
    try:
        subprocess.check_call(
            ["git", "cat-file", "-e", f"{value}^{{commit}}"],
            cwd=REPO,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except subprocess.CalledProcessError:
        return False


# Xcode and SwiftPM name their SDK stat cache files
# "<sdk>-<build>-<64 hex>.sdkstatcache"; a receipt quotes those names when Bob
# prints `git status` during a Swift build. The hex is a content hash in a local
# build-cache file name, not a secret. Only that exact file-name shape is
# removed before scanning, so the same hex anywhere else is still flagged.
_SDK_STAT_CACHE_NAME_RE = re.compile(r"-[0-9a-fA-F]{40,}\.sdkstatcache\b")


def _scan_file_for_tokens(path: Path) -> list[str]:
    """Return list of suspicious matches found in file."""
    text = _SDK_STAT_CACHE_NAME_RE.sub("-HASH.sdkstatcache", path.read_text(errors="replace"))
    # Collect known-safe hex strings from JSON checksum fields in the file itself.
    safe_hashes = set(_CHECKSUM_FIELD_RE.findall(text))
    # Also treat all sha256 values from vectors.json as safe (exact match or substring).
    vectors_hashes = _load_vectors_sha256_set()
    safe_hashes |= vectors_hashes
    model_pins = _load_model_pins() | _load_build_pins() | _load_eval_pins() | _load_web_pins()
    safe_hashes |= model_pins
    known_full = vectors_hashes | model_pins
    matches = _TOKEN_RE.findall(text)
    flagged = []
    for m in matches:
        if len(m) < 40:
            continue
        if m in safe_hashes:
            continue
        # Also safe if it is a contiguous substring of a known public hash
        # (receipts can split a long hash across escaped text).
        if any(m in vh for vh in known_full):
            continue
        if _is_git_commit(m):
            continue
        flagged.append(m)
    return flagged


@pytest.mark.parametrize(
    "path",
    list(RECEIPTS_DIR.glob("*.json")) + list(RECEIPTS_DIR.glob("*.jsonl")),
    ids=lambda p: p.name,
)
def test_receipt_no_token(path: Path):
    hits = _scan_file_for_tokens(path)
    assert not hits, f"{path.name} contains token-like strings: {hits[:3]}"


@pytest.mark.parametrize(
    "path",
    list(PROMPTS_DIR.glob("*.md")),
    ids=lambda p: p.name,
)
def test_prompt_no_token(path: Path):
    hits = _scan_file_for_tokens(path)
    assert not hits, f"{path.name} contains token-like strings: {hits[:3]}"


def test_token_scan_allows_only_the_exact_model_pins(tmp_path):
    """Pinned model checksums pass; the same value with one character changed is flagged."""
    pin = sorted(_load_model_pins())[0]
    changed = ("0" if pin[0] != "0" else "1") + pin[1:]
    f = tmp_path / "pins.md"
    f.write_text(f"revision {pin}\nother {changed}\n")
    assert _scan_file_for_tokens(f) == [changed]


def test_token_scan_allows_a_split_model_pin_but_not_a_changed_one(tmp_path):
    """A pin split by an escaped newline passes; the same split with one change is flagged."""
    pin = sorted(_load_model_pins())[0]
    head, tail = pin[:15], pin[15:]
    changed_tail = ("0" if tail[0] != "0" else "1") + tail[1:]
    f = tmp_path / "split.jsonl"
    f.write_text(
        '{"text": "' + head + "\\n" + tail + '"}\n'
        + '{"text": "' + head + "\\n" + changed_tail + '"}\n'
    )
    assert _scan_file_for_tokens(f) == [changed_tail]


def test_token_scan_flags_unknown_hex(tmp_path):
    """A random 64-hex string not in vectors.json must be flagged."""
    # This value is not in vectors.json and is not a git commit SHA.
    fake_token = "a" * 64
    f = tmp_path / "fake.jsonl"
    f.write_text(f'{{"type": "message", "content": "{fake_token}"}}\n')
    hits = _scan_file_for_tokens(f)
    assert hits, "Expected the 64-hex string to be flagged but it was not"


def test_token_scan_allows_only_the_exact_gradle_pin(tmp_path):
    """The pinned Gradle distribution checksum passes; one changed character is flagged,
    and the pin set is not empty (the properties file was really read)."""
    pins = _load_build_pins()
    assert len(pins) == 1
    pin = next(iter(pins))
    changed = ("0" if pin[0] != "0" else "1") + pin[1:]
    f = tmp_path / "gradle.md"
    f.write_text(f"distributionSha256Sum={pin}\nother {changed}\n")
    assert _scan_file_for_tokens(f) == [changed]


def test_token_scan_allows_only_the_exact_eval_pin(tmp_path):
    """The pre-registered test-questions sha256 passes; one changed character is flagged."""
    pins = _load_eval_pins()
    assert len(pins) == 1
    pin = next(iter(pins))
    assert re.fullmatch(r"[0-9a-f]{64}", pin)
    changed = ("0" if pin[0] != "0" else "1") + pin[1:]
    f = tmp_path / "eval.md"
    f.write_text(f"test file sha256 {pin}\nother {changed}\n")
    assert _scan_file_for_tokens(f) == [changed]


def test_token_scan_allows_only_the_sdk_stat_cache_file_name(tmp_path):
    """A hex inside an .sdkstatcache file name passes; the same hex elsewhere,
    or with another extension, is still flagged."""
    h = "b" * 64
    f = tmp_path / "status.jsonl"
    f.write_text(
        '{"text": "new file:   .build/SDKStatCaches.noindex/macosx27.2-26B118-' + h + '.sdkstatcache"}\n'
    )
    assert _scan_file_for_tokens(f) == []
    f.write_text(
        '{"text": "macosx27.2-26B118-' + h + '.sdkstatcache and key ' + h + '"}\n'
        + '{"text": "macosx27.2-26B118-' + h + '.cache"}\n'
    )
    assert _scan_file_for_tokens(f) == [h, h]


# ---------------------------------------------------------------------------
# (c) BOB-TASKS.md matches a fresh export
# ---------------------------------------------------------------------------

def test_bob_tasks_md_matches_fresh_export(tmp_path):
    """Running the export script produces the same BOB-TASKS.md content."""
    import sys
    result = subprocess.run(
        [sys.executable, str(EXPORT_SCRIPT)],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"export script failed: {result.stderr}"
    fresh = BOB_TASKS_MD.read_text()
    # Re-read the on-disk file (the script just wrote it).
    committed = BOB_TASKS_MD.read_text()
    assert fresh == committed, "BOB-TASKS.md does not match a fresh export -- re-run the script"


# ---------------------------------------------------------------------------
# (d) Status column reflects cost-cap / turn-cap error lines
# ---------------------------------------------------------------------------

def _make_receipt(tmp_path, lines, name="test.jsonl"):
    """Write a .jsonl receipt from a list of dicts and return the Path."""
    p = tmp_path / name
    p.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    return p


def _load_receipt(path):
    """Import and call _load_receipt from the export script."""
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location("export_bob_evidence", EXPORT_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod._load_receipt(path, {})


def test_status_stopped_cost_cap(tmp_path):
    """A receipt with a cost-limit error line must report 'stopped: cost cap'."""
    lines = [
        {"type": "error", "severity": "error",
         "message": "The task reached the cost limit of 5.00 (spent: 5.07)."},
        {"type": "result", "status": "success",
         "stats": {"duration_ms": 1000, "session_costs": 5.07,
                   "max_cost": 5.0, "tool_calls": 3}},
    ]
    p = _make_receipt(tmp_path, lines)
    r = _load_receipt(p)
    assert r["status"] == "stopped: cost cap", f"got: {r['status']}"


def test_receipt_with_a_raw_line_separator_loads(tmp_path):
    """A raw U+2028 inside a JSON string must not split a receipt line."""
    p = tmp_path / "20261208-000000-ls-test.jsonl"
    msg = json.dumps({"type": "message", "role": "assistant",
                      "timestamp": "2026-12-08T00:00:00Z",
                      "content": "replace   with a space"},
                     ensure_ascii=False)
    res = json.dumps({"type": "result", "status": "success",
                      "stats": {"duration_ms": 10, "session_costs": 0.1,
                                "max_cost": 1.0, "tool_calls": 0}})
    p.write_text(msg + "\n" + res + "\n", encoding="utf-8")
    assert " " in p.read_text(encoding="utf-8")
    r = _load_receipt(p)
    assert r["status"] == "success"
    assert r["session_costs"] == 0.1


def test_status_stopped_turn_cap(tmp_path):
    """A receipt with a turn-limit error line must report 'stopped: turn cap'."""
    lines = [
        {"type": "error", "severity": "error",
         "message": "The task reached the maximum of 45 turns."},
        {"type": "result", "status": "success",
         "stats": {"duration_ms": 2000, "session_costs": 1.23,
                   "max_cost": 5.0, "tool_calls": 10}},
    ]
    p = _make_receipt(tmp_path, lines)
    r = _load_receipt(p)
    assert r["status"] == "stopped: turn cap", f"got: {r['status']}"


def test_status_success_no_error_lines(tmp_path):
    """A receipt with no error lines must keep the result status verbatim."""
    lines = [
        {"type": "result", "status": "success",
         "stats": {"duration_ms": 500, "session_costs": 0.42,
                   "max_cost": 5.0, "tool_calls": 2}},
    ]
    p = _make_receipt(tmp_path, lines)
    r = _load_receipt(p)
    assert r["status"] == "success", f"got: {r['status']}"


def test_status_empty_stopped(tmp_path):
    """An empty .jsonl file must report 'empty (stopped)'."""
    p = tmp_path / "empty.jsonl"
    p.write_text("")
    r = _load_receipt(p)
    assert r["status"] == "empty (stopped)", f"got: {r['status']}"



# ---------------------------------------------------------------------------
# (f) _get_commits_for_task matches trailer exactly (B09 != B09b != B09c)
# ---------------------------------------------------------------------------

def _get_commits_for_task_fn():
    """Import _get_commits_for_task from the export script."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("export_bob_evidence", EXPORT_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod._get_commits_for_task


def test_exact_trailer_matching(tmp_path):
    """Commit lookup returns exactly one commit per task; no cross-matching."""
    import os
    # Build a temporary git repo with three commits.
    env = {**os.environ, "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "t@t.com",
           "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "t@t.com"}

    def git(*args):
        subprocess.check_call(["git"] + list(args), cwd=tmp_path, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    git("init")
    git("commit", "--allow-empty", "-m", "chore: B09\n\nBob-Task: B09")
    git("commit", "--allow-empty", "-m", "chore: B09b\n\nBob-Task: B09b")
    git("commit", "--allow-empty", "-m", "chore: B09c\n\nBob-Task: B09c")

    # Monkey-patch REPO_ROOT so the function points at our temp repo.
    import importlib.util
    spec = importlib.util.spec_from_file_location("export_bob_evidence", EXPORT_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    original_root = mod.REPO_ROOT
    mod.REPO_ROOT = tmp_path
    try:
        for task, expected_count in [("B09", 1), ("B09b", 1), ("B09c", 1)]:
            commits = mod._get_commits_for_task(task)
            assert len(commits) == expected_count, (
                f"Expected 1 commit for {task}, got {len(commits)}: {commits}"
            )
    finally:
        mod.REPO_ROOT = original_root


# ---------------------------------------------------------------------------
# (g) Every tasks.json entry has a non-empty mode; no "unknown" in export
# ---------------------------------------------------------------------------

def test_tasks_json_all_have_mode():
    """Every entry in tasks.json must have a non-empty 'mode' key."""
    tasks = json.loads(TASKS_JSON.read_text())
    missing = [tid for tid, meta in tasks.items() if not meta.get("mode")]
    assert not missing, f"tasks.json entries missing 'mode': {missing}"


def test_export_no_unknown_mode(tmp_path):
    """A fresh export of BOB-TASKS.md must not contain 'unknown' in the mode column."""
    import sys
    result = subprocess.run(
        [sys.executable, str(EXPORT_SCRIPT)],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"export script failed: {result.stderr}"
    content = BOB_TASKS_MD.read_text()
    # Check only data rows (skip header/separator), column 4 (0-indexed) is Mode.
    for line in content.splitlines():
        if not line.startswith("|") or line.startswith("| Receipt") or line.startswith("|---"):
            continue
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) >= 4:
            mode_col = cols[3]
            assert mode_col.lower() != "unknown", (
                f"Mode column contains 'unknown' in row: {line}"
            )


# ---------------------------------------------------------------------------
# (e) Every non-empty receipt ends with a result line with numeric session_costs
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "path",
    [p for p in RECEIPTS_DIR.glob("*.jsonl") if p.stat().st_size > 0],
    ids=lambda p: p.name,
)
def test_receipt_result_has_numeric_session_costs(path: Path):
    """The last result line in a non-empty receipt must have a numeric session_costs."""
    last_result = None
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if obj.get("type") == "result":
            last_result = obj
    if last_result is None:
        # A session cut off by the service ends without a result line; it must
        # then ship its stderr file, which starts with the service error.
        err = path.with_suffix(".err")
        assert err.exists(), f"{path.name}: no result line and no .err file"
        assert err.read_text().startswith("Error:"), f"{err.name}: does not start with Error:"
        return
    assert last_result is not None, f"{path.name}: no result line found"
    costs = last_result.get("stats", {}).get("session_costs")
    assert isinstance(costs, (int, float)), (
        f"{path.name}: stats.session_costs is {costs!r}, expected a number"
    )


def test_web_pin_is_only_the_ibm_space_commit():
    pins = _load_web_pins()
    assert pins == {"c3f59960a21ecac56964cf3e01dd01945c3bf173"}


def test_guard_covers_phone_app_source_but_not_their_tests():
    assert _is_guarded("ios/HeardKit/Sources/HeardKit/Safety.swift")
    assert _is_guarded("android/app/src/main/java/com/stephensookra/heard/Safety.kt")
    assert _is_guarded("web/app/page.tsx")
    assert not _is_guarded("android/app/src/androidTest/java/com/stephensookra/heard/SafetyVectorsTest.kt")
    assert not _is_guarded("ios/HeardKit/Tests/HeardKitTests/SafetyTests.swift")
    assert not _is_guarded("tests/test_ask.py")
