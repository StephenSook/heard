#!/usr/bin/env python3
"""scripts/export_bob_evidence.py

Reads every receipt in bob_sessions/receipts/ and writes docs/BOB-TASKS.md
with one row per receipt.

Receipt formats:
  - .json  : single JSON object (the result line itself)
  - .jsonl : one JSON object per line; last "result" type line holds stats

Task mapping is read from bob_sessions/tasks.json.
"""

import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
RECEIPTS_DIR = REPO_ROOT / "bob_sessions" / "receipts"
PROMPTS_DIR = REPO_ROOT / "bob_sessions" / "prompts"
TASKS_JSON = REPO_ROOT / "bob_sessions" / "tasks.json"
OUT_FILE = REPO_ROOT / "docs" / "BOB-TASKS.md"


def _load_tasks() -> dict:
    """Load task metadata from bob_sessions/tasks.json."""
    return json.loads(TASKS_JSON.read_text())


def _build_slug_to_task(tasks: dict) -> dict[str, str]:
    """Build a mapping from receipt slug to task id."""
    result = {}
    for task_id, meta in tasks.items():
        for slug in meta.get("receipt_slugs", []):
            result[slug] = task_id
    return result


def _infer_task(filename: str, slug_to_task: dict[str, str]) -> str:
    """Map a receipt filename stem to a task id."""
    for slug, task_id in slug_to_task.items():
        if slug in filename:
            return task_id
    return "UNKNOWN"



def _load_receipt(path: Path, slug_to_task: dict[str, str]) -> dict:
    """Load a receipt file and return a normalised dict."""
    suffix = path.suffix.lower()
    result = {
        "_filename": path.name,
        "_task": _infer_task(path.stem, slug_to_task),
        "status": "unknown",
        "duration_ms": None,
        "session_costs": None,
        "max_cost": None,
        "tool_calls": None,
        "turns": None,
    }

    if suffix == ".json":
        try:
            obj = json.loads(path.read_text())
            result["status"] = obj.get("status", "unknown")
            stats = obj.get("stats", {})
            result["duration_ms"] = stats.get("duration_ms")
            result["session_costs"] = stats.get("session_costs")
            result["max_cost"] = stats.get("max_cost")
            result["tool_calls"] = stats.get("tool_calls")
        except json.JSONDecodeError:
            result["status"] = "parse-error"

    elif suffix == ".jsonl":
        # Split on "\n" only: str.splitlines() also breaks on U+2028 and
        # U+2029, which can appear raw inside a JSON string in a receipt.
        lines = path.read_text().split("\n")
        if not any(line.strip() for line in lines):
            result["status"] = "empty (stopped)"
            return result
        # Count turns and tool calls from stream
        tool_call_count = 0
        last_result = None
        stopped_reason = None
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = obj.get("type", "")
            if t == "tool_use":
                tool_call_count += 1
            if t == "result":
                last_result = obj
            if t == "error" and obj.get("severity") == "error":
                msg = obj.get("message", "")
                if "cost limit" in msg or "cost cap" in msg:
                    stopped_reason = "stopped: cost cap"
                elif "maximum" in msg and "turn" in msg.lower():
                    stopped_reason = "stopped: turn cap"
        # Count assistant turns as number of distinct assistant message sequences
        messages = [
            json.loads(l)
            for l in lines
            if l.strip() and "role" in l
        ]
        assistant_messages = [m for m in messages if m.get("role") == "assistant"]
        # Group consecutive assistant fragments into turns
        turns_set = set()
        for msg in assistant_messages:
            ts = msg.get("timestamp", "")[:19]
            turns_set.add(ts[:16])  # group by minute
        turn_count = len(turns_set)

        if last_result:
            stats = last_result.get("stats", {})
            status = stopped_reason if stopped_reason else last_result.get("status", "unknown")
            result["status"] = status
            result["duration_ms"] = stats.get("duration_ms")
            result["session_costs"] = stats.get("session_costs")
            result["max_cost"] = stats.get("max_cost")
            result["tool_calls"] = tool_call_count
            result["turns"] = turn_count
        elif stopped_reason:
            result["status"] = stopped_reason
        else:
            # A session cut off by the service has no result line. Its stderr
            # file, committed beside the receipt, says why.
            err = path.with_suffix(".err")
            first = err.read_text().strip().splitlines()[0] if err.exists() and err.read_text().strip() else ""
            if first:
                result["status"] = "aborted: " + first.replace("|", "/")[:80]
                result["tool_calls"] = tool_call_count
                result["turns"] = turn_count
            else:
                result["status"] = "empty (stopped)"

    return result


def _get_commits_for_task(task: str) -> list[str]:
    """Return list of short SHAs for commits whose Bob-Task trailer matches task exactly."""
    try:
        # Fetch full commit messages separated by NUL so we can parse line-by-line.
        out = subprocess.check_output(
            ["git", "log", "--format=%h%x00%B%x01", "--grep", f"Bob-Task: {task}"],
            cwd=REPO_ROOT,
            text=True,
        )
    except subprocess.CalledProcessError:
        return []
    # Split on record separator \x01; each record is "<sha>\x00<body>".
    results = []
    for record in out.split("\x01"):
        record = record.strip()
        if not record:
            continue
        sha, _, body = record.partition("\x00")
        sha = sha.strip()
        # Keep only if one line in the body matches exactly ^Bob-Task: <task>$
        if any(
            re.fullmatch(r"Bob-Task:\s*" + re.escape(task), line.strip())
            for line in body.splitlines()
        ):
            results.append(sha)
    return results


def _fmt_cost(val) -> str:
    if val is None:
        return "-"
    return f"{float(val):.3f}"


def _fmt_ms(val) -> str:
    if val is None:
        return "-"
    ms = int(val)
    s = ms // 1000
    return f"{s}s"


def _fmt_int(val) -> str:
    if val is None:
        return "-"
    return str(int(val))


def main() -> None:
    tasks = _load_tasks()
    slug_to_task = _build_slug_to_task(tasks)
    task_order = list(tasks.keys())

    receipts = sorted(RECEIPTS_DIR.glob("*.*"))

    # Build table rows
    rows: list[dict] = []

    for path in receipts:
        if path.suffix.lower() not in (".json", ".jsonl"):
            continue
        r = _load_receipt(path, slug_to_task)
        task = r["_task"]
        meta = tasks.get(task, {"plan_step": "?", "prompt_file": ""})
        prompt_file = meta.get("prompt_file", "")
        plan_step = meta.get("plan_step", "?")
        mode = meta.get("mode")
        if not mode:
            raise ValueError(f"Task {task!r} in tasks.json has no 'mode' key -- add one and re-run.")
        commits = _get_commits_for_task(task)
        commit_str = " ".join(commits) if commits else "-"
        rows.append({
            "receipt": r["_filename"],
            "task": task,
            "plan_step": plan_step,
            "mode": mode,
            "prompt_file": prompt_file or "-",
            "cap_bobcoins": _fmt_cost(r.get("max_cost")),
            "cost_bobcoins": _fmt_cost(r.get("session_costs")),
            "turns": _fmt_int(r.get("turns")),
            "tool_calls": _fmt_int(r.get("tool_calls")),
            "duration": _fmt_ms(r.get("duration_ms")),
            "commits": commit_str,
            "status": r.get("status", "unknown"),
        })

    # Write output
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_FILE, "w") as fh:
        fh.write("# BOB-TASKS.md\n\n")
        fh.write("One row per Bob session receipt. Generated by scripts/export_bob_evidence.py.\n\n")
        header = (
            "| Receipt | Task | Plan Step | Mode | Prompt File | "
            "Cap (Bobcoins) | Cost (Bobcoins) | Turns | Tool Calls | Duration | "
            "Commit SHAs | Status |\n"
        )
        sep = (
            "|---------|------|-----------|------|-------------|"
            "--------------|----------------|-------|------------|----------|"
            "-------------|--------|\n"
        )
        fh.write(header)
        fh.write(sep)
        for row in rows:
            fh.write(
                f"| {row['receipt']} | {row['task']} | {row['plan_step']} | "
                f"{row['mode']} | {row['prompt_file']} | {row['cap_bobcoins']} | "
                f"{row['cost_bobcoins']} | {row['turns']} | {row['tool_calls']} | "
                f"{row['duration']} | {row['commits']} | {row['status']} |\n"
            )
    print(f"Wrote {len(rows)} rows to {OUT_FILE}")


if __name__ == "__main__":
    main()
