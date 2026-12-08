"""Live end-to-end probe for heard-voices.vercel.app.

Usage: python scripts/live_probe.py [BASE_URL]

Prints one line per check:
  PASS <name>
  FAIL <name>: <reason>

Exits 0 only when every check passed and at least 6 checks ran.
"""

import json
import sys
import time
import urllib.error
import urllib.request

DEFAULT_BASE = "https://heard-voices.vercel.app"
TIMEOUT = 120
RETRY_WAIT = 10
MIN_CHECKS = 6


def _fetch(url, *, method="GET", data=None, headers=None):
    """Return (status_code, body_bytes).  One retry on network error."""
    req_headers = headers or {}
    if data is not None and "Content-Type" not in req_headers:
        req_headers = dict(req_headers)
        req_headers["Content-Type"] = "application/json"
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()
        except urllib.error.URLError:
            if attempt == 0:
                time.sleep(RETRY_WAIT)
            else:
                raise


# ---------------------------------------------------------------------------
# Individual checks -- each takes a fetch(url, **kw) callable
# ---------------------------------------------------------------------------


def check_home(fetch, base):
    status, body = fetch(base + "/")
    if status != 200:
        return False, "HTTP " + str(status)
    text = body.decode("utf-8", errors="replace")
    if "<title>Heard</title>" not in text:
        return False, "missing <title>Heard</title>"
    needle = "Heard is not affiliated with or endorsed by FDA."
    if needle not in text:
        return False, "missing disclaimer"
    return True, ""


def check_health(fetch, base):
    status, body = fetch(base + "/api/health")
    if status != 200:
        return False, "HTTP " + str(status)
    try:
        data = json.loads(body)
    except Exception:
        return False, "not JSON"
    if data.get("status") != "ok":
        return False, "status is " + repr(data.get("status"))
    return True, ""


def check_meetings(fetch, base):
    status, body = fetch(base + "/api/meetings")
    if status != 200:
        return False, "HTTP " + str(status)
    try:
        data = json.loads(body)
    except Exception:
        return False, "not JSON"
    meetings = data if isinstance(data, list) else data.get("meetings", [])
    if len(meetings) < 20:
        return False, "only " + str(len(meetings)) + " meetings"
    return True, ""


def check_evidence(fetch, base):
    status, body = fetch(base + "/api/evidence")
    if status != 200:
        return False, "HTTP " + str(status)
    try:
        data = json.loads(body)
    except Exception:
        return False, "not JSON"
    if data.get("status") != "ok":
        return False, "status is " + repr(data.get("status"))
    splits = data.get("splits", {})
    for name in ("dev", "test"):
        split = splits.get(name)
        if split is None:
            return False, "missing split " + name
        if not split.get("recomputed_matches"):
            return False, "split " + name + " recomputed_matches is not true"
        problems = split.get("problems", [])
        if problems:
            return False, "split " + name + " has problems: " + str(problems)
    return True, ""


def check_ask(fetch, base):
    payload = {
        "question": "What can I do when the hospital doctor treats me like a drug seeker while I am in a crisis?",
        "meeting_id": "C26",
        "not_now": False,
    }
    status, body = fetch(
        base + "/api/ask",
        method="POST",
        data=payload,
    )
    if status not in (200, 429):
        return False, "HTTP " + str(status)
    try:
        data = json.loads(body)
    except Exception:
        return False, "not JSON"
    result_status = data.get("status")
    if result_status == "resting":
        # One call from a fresh runner never trips the per-client limit, so resting here
        # means the hourly pool is spent or Granite is unreachable or out of credit.
        return False, "resting: model quota spent or Granite unavailable"
    if result_status != "play":
        return False, "status is " + repr(result_status)
    if not data.get("label"):
        return False, "play result missing label"
    if "Sickle Cell Disease" not in data["label"]:
        return False, "play result is not from the picked meeting"
    if not data.get("source_url"):
        return False, "play result missing source_url"
    clip = data.get("clip") or {}
    if not clip.get("video_id"):
        return False, "play result missing video_id"
    return True, ""


def check_mcp(fetch, base):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    status, body = fetch(
        base + "/api/mcp",
        method="POST",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    if status != 200:
        return False, "HTTP " + str(status)
    text = body.decode("utf-8", errors="replace")
    # SSE responses wrap JSON in data: lines
    raw = text
    for line in text.splitlines():
        if line.startswith("data:"):
            raw = line[len("data:"):].strip()
            break
    try:
        data = json.loads(raw)
    except Exception:
        return False, "not JSON: " + raw[:120]
    tools = data.get("result", {}).get("tools", [])
    names = {t.get("name") for t in tools}
    for expected in ("ask_heard", "list_meetings"):
        if expected not in names:
            return False, "missing tool " + expected
    return True, ""


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

CHECKS = [
    ("home", check_home),
    ("health", check_health),
    ("meetings", check_meetings),
    ("evidence", check_evidence),
    ("ask", check_ask),
    ("mcp", check_mcp),
]


def run(base, fetch=None):
    if fetch is None:
        fetch = _fetch
    base = base.rstrip("/")
    passed = 0
    failed = 0
    for name, fn in CHECKS:
        try:
            ok, reason = fn(fetch, base)
        except urllib.error.URLError as exc:
            ok, reason = False, "network error: " + str(exc)
        if ok:
            msg = "PASS " + name
            if reason:
                msg += ": " + reason
            print(msg)
            passed += 1
        else:
            print("FAIL " + name + ": " + reason)
            failed += 1
    total = passed + failed
    if total < MIN_CHECKS:
        print("FAIL: only " + str(total) + " checks ran (need " + str(MIN_CHECKS) + ")")
        return False
    return failed == 0


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE
    ok = run(base)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
