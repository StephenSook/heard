#!/usr/bin/env python3
"""scripts/export_bob_evidence.py

Reads every receipt in bob_sessions/receipts/ and writes docs/BOB-TASKS.md
with one row per receipt.

Receipt formats:
  - .json  : single JSON object (the result line itself)
  - .jsonl : one JSON object per line; last "result" type line holds stats

Task mapping by filename segment:
  smoke / smoke2  -> B00 (smoke runs)
  01-plan         -> B01
  02-plan-fixes   -> B02
  03-step1        -> B03
  (extend as new tasks are added)

Prompt mapping:
  B01 -> bob_sessions/prompts/01-plan.md
  B02 -> bob_sessions/prompts/02-plan-fixes.md
  B03 -> bob_sessions/prompts/03-step1.md

Plan step mapping:
  B00 -> (smoke)
  B01 -> Step 1 (plan)
  B02 -> Step 1 (plan fixes)
  B03 -> Step 1
"""

import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
RECEIPTS_DIR = REPO_ROOT / "bob_sessions" / "receipts"
PROMPTS_DIR = REPO_ROOT / "bob_sessions" / "prompts"
OUT_FILE = REPO_ROOT / "docs" / "BOB-TASKS.md"

# Ordered task list for consistent output
TASK_ORDER = ["B00", "B01", "B02", "B03", "B04"]

TASK_META = {
    "B00": {"plan_step": "(smoke)", "prompt_file": ""},
    "B01": {"plan_step": "Step 1 (plan)", "prompt_file": "01-plan.md"},
    "B02": {"plan_step": "Step 1 (plan fixes)", "prompt_file": "02-plan-fixes.md"},
    "B03": {"plan_step": "Step 1", "prompt_file": "03-step1.md"},
    "B04": {"plan_step": "Step 1 (fixes)", "prompt_file": "04-step1-fixes.md"},
}

FILENAME_TO_TASK = {
    "smoke": "B00",
    "smoke2": "B00",
    "01-plan": "B01",
    "02-plan-fixes": "B02",
    "03-step1": "B03",
    "04-step1-fixes": "B04",
}


def _infer_task(filename: str) -> str:
    """Map a receipt filename stem to a task id."""
    stem = filename
    for key, task in FILENAME_TO_TASK.items():
        if key in stem:
            return task
    return "UNKNOWN"


def _infer_mode(result: dict) -> str:
    """Infer mode from receipt content if possible."""
    task_id_map = {
        "B00": "Ask",
        "B01": "Plan",
        "B02": "Plan",
        "B03": "Agent",
        "B04": "Agent",
    }
    return task_id_map.get(result.get("_task"), "unknown")


def _load_receipt(path: Path) -> dict:
    """Load a receipt file and return a normalised dict."""
    suffix = path.suffix.lower()
    result = {
        "_filename": path.name,
        "_task": _infer_task(path.stem),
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
        lines = path.read_text().splitlines()
        if not any(line.strip() for line in lines):
            result["status"] = "empty (stopped)"
            return result
        # Count turns and tool calls from stream
        turn_count = 0
        tool_call_count = 0
        last_result = None
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = obj.get("type", "")
            if t == "message" and obj.get("role") == "assistant":
                # Count assistant message chunks as 1 turn change per role switch
                # We track unique assistant turns by content
                pass
            if t == "tool_use":
                tool_call_count += 1
            if t == "result":
                last_result = obj
        # Count assistant turns as number of distinct assistant message sequences
        # Simpler: count messages where role == "assistant" and content is non-fragment
        # Actually just count messages from the stream for display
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
            result["status"] = last_result.get("status", "unknown")
            result["duration_ms"] = stats.get("duration_ms")
            result["session_costs"] = stats.get("session_costs")
            result["max_cost"] = stats.get("max_cost")
            result["tool_calls"] = tool_call_count
            result["turns"] = turn_count
        else:
            result["status"] = "empty (stopped)"

    return result


def _get_commits_for_task(task: str) -> list[str]:
    """Return list of short SHAs for commits carrying a Bob-Task trailer."""
    try:
        out = subprocess.check_output(
            ["git", "log", "--oneline", "--grep", f"Bob-Task: {task}"],
            cwd=REPO_ROOT,
            text=True,
        )
        return [line.split()[0] for line in out.splitlines() if line.strip()]
    except subprocess.CalledProcessError:
        return []


def _fmt_cost(val) -> str:
    if val is None:
        return "-"
    return f"${float(val):.4f}"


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
    receipts = sorted(RECEIPTS_DIR.glob("*.*"))

    # Group receipts by task
    by_task: dict[str, list[dict]] = {}
    for path in receipts:
        if path.suffix.lower() not in (".json", ".jsonl"):
            continue
        r = _load_receipt(path)
        task = r["_task"]
        by_task.setdefault(task, []).append(r)

    # Build table rows
    rows: list[dict] = []
    seen_tasks = set()

    for path in receipts:
        if path.suffix.lower() not in (".json", ".jsonl"):
            continue
        r = _load_receipt(path)
        task = r["_task"]
        seen_tasks.add(task)
        meta = TASK_META.get(task, {"plan_step": "?", "prompt_file": ""})
        prompt_file = meta["prompt_file"]
        plan_step = meta["plan_step"]
        mode = _infer_mode(r)
        commits = _get_commits_for_task(task)
        commit_str = " ".join(commits) if commits else "-"
        rows.append({
            "receipt": r["_filename"],
            "task": task,
            "plan_step": plan_step,
            "mode": mode,
            "prompt_file": prompt_file or "-",
            "cost_cap": _fmt_cost(r.get("max_cost")),
            "actual_cost": _fmt_cost(r.get("session_costs")),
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
            "Cost Cap | Actual Cost | Turns | Tool Calls | Duration | "
            "Commit SHAs | Status |\n"
        )
        sep = (
            "|---------|------|-----------|------|-------------|"
            "----------|-------------|-------|------------|----------|"
            "-------------|--------|\n"
        )
        fh.write(header)
        fh.write(sep)
        for row in rows:
            fh.write(
                f"| {row['receipt']} | {row['task']} | {row['plan_step']} | "
                f"{row['mode']} | {row['prompt_file']} | {row['cost_cap']} | "
                f"{row['actual_cost']} | {row['turns']} | {row['tool_calls']} | "
                f"{row['duration']} | {row['commits']} | {row['status']} |\n"
            )
    print(f"Wrote {len(rows)} rows to {OUT_FILE}")


if __name__ == "__main__":
    main()
