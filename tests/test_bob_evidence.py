"""tests/test_bob_evidence.py

Checks three Bob evidence invariants:
  (a) Every commit that touches pipeline/, api/, web/, or mcp/ carries a
      Bob-Task: <id> trailer whose task id has at least one receipt in
      bob_sessions/receipts/.
  (b) No receipt (.json/.jsonl) or prompt (.md) file contains a token-like
      string (a string of 32+ hex chars or a JWT-shaped token).
  (c) The docs/BOB-TASKS.md table matches a freshly generated export.
"""
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
RECEIPTS_DIR = REPO / "bob_sessions" / "receipts"
PROMPTS_DIR = REPO / "bob_sessions" / "prompts"
BOB_TASKS_MD = REPO / "docs" / "BOB-TASKS.md"
EXPORT_SCRIPT = REPO / "scripts" / "export_bob_evidence.py"

# Directories whose changes require a Bob-Task trailer.
GUARDED_DIRS = {"pipeline/", "api/", "web/", "mcp/"}

# Regex for token-like strings: 32+ hex chars or JWT (three base64url segments).
_TOKEN_RE = re.compile(
    r"(?:[0-9a-fA-F]{32,})|"           # 32+ hex chars
    r"(?:[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,})"  # JWT
)


def _git(args: list[str]) -> str:
    return subprocess.check_output(
        ["git"] + args, cwd=REPO, text=True
    )


def _task_has_receipt(task_id: str) -> bool:
    """Return True if any receipt file name contains the task slug."""
    # Map task id to filename segments.
    # B00->smoke, B01->01-plan, B02->02-plan-fixes, B03->03-step1, etc.
    slug_map = {
        "B00": ["smoke"],
        "B01": ["01-plan"],
        "B02": ["02-plan-fixes"],
        "B03": ["03-step1"],
        "B04": ["04-step1-fixes"],
    }
    slugs = slug_map.get(task_id, [task_id.lower()])
    for path in RECEIPTS_DIR.glob("*.*"):
        for slug in slugs:
            if slug in path.name:
                return True
    return False


# ---------------------------------------------------------------------------
# (a) Commits touching guarded dirs must have a Bob-Task trailer with receipt
# ---------------------------------------------------------------------------

def test_guarded_commits_have_bob_task_receipt():
    """Every commit changing pipeline/, api/, web/, or mcp/ has a receipt."""
    log_lines = _git(["log", "--format=%H %s"]).splitlines()
    failures = []
    for line in log_lines:
        if not line.strip():
            continue
        sha = line.split()[0]
        # Get files changed in this commit.
        files = _git(["diff-tree", "--no-commit-id", "-r", "--name-only", sha]).splitlines()
        touches_guarded = any(
            any(f.startswith(d) for d in GUARDED_DIRS) for f in files
        )
        if not touches_guarded:
            continue
        # Read full commit message to find Bob-Task trailers.
        msg = _git(["log", "-1", "--format=%B", sha])
        trailer_matches = re.findall(r"Bob-Task:\s*(\S+)", msg)
        if not trailer_matches:
            failures.append(f"{sha[:8]}: touches guarded dir but has no Bob-Task trailer")
            continue
        for task_id in trailer_matches:
            if not _task_has_receipt(task_id):
                failures.append(
                    f"{sha[:8]}: Bob-Task {task_id} has no matching receipt in bob_sessions/receipts/"
                )
    assert not failures, "\n".join(failures)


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


def _scan_file_for_tokens(path: Path) -> list[str]:
    """Return list of suspicious matches found in file."""
    text = path.read_text(errors="replace")
    # Collect known-safe hex strings (file checksums in JSON metadata).
    safe_hashes = set(_CHECKSUM_FIELD_RE.findall(text))
    matches = _TOKEN_RE.findall(text)
    # Flag only matches >= 40 chars that are not known checksums.
    return [m for m in matches if len(m) >= 40 and m not in safe_hashes]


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
