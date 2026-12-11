"""Live end-to-end probe for heard-voices.vercel.app.

Usage: python scripts/live_probe.py [BASE_URL]

Prints one line per check:
  PASS <name>
  FAIL <name>: <reason>

Exits 0 only when every check passed and every check in CHECKS ran.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

DEFAULT_BASE = "https://heard-voices.vercel.app"
TIMEOUT = 120
RETRY_WAIT = 10
MIN_CHECKS = 16

# A clip that plays on the hero meeting, and one on data/removed_clips.txt.
SHARE_CLIP = "C26-239-10-0"
REMOVED_CLIP = "C23-94-18-0"
# The pinned file "Ask out loud" loads first (web/lib/asr.mjs ASR_SOURCE; a test keeps them equal).
SPEECH_ENGINE_URL = (
    "https://huggingface.co/spaces/ibm-granite/granite-speech-streaming-webgpu/resolve/"
    "c3f59960a21ecac56964cf3e01dd01945c3bf173/granite-engine.js"
)
# A link-preview bot gets the clip title in the page head instead of the redirect.
PREVIEW_BOT = {"User-Agent": "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)"}
ANDROID_RELEASE_API = "https://api.github.com/repos/StephenSook/heard/releases/latest"


def github_api_headers():
    """Headers for api.github.com. In GitHub Actions the workflow's own read-only
    token is passed in GITHUB_TOKEN: unauthenticated calls from shared runners hit
    the 60-an-hour limit and come back 403 (live probe run 48678624070, Dec 11)."""
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = "Bearer " + token
    return headers
MCP_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}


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
    for name in ("dev", "test", "test-addendum"):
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


def _mcp_json(body):
    """Parse an MCP HTTP reply; SSE replies wrap the JSON in a data: line."""
    text = body.decode("utf-8", errors="replace")
    raw = text
    for line in text.splitlines():
        if line.startswith("data:"):
            raw = line[len("data:"):].strip()
            break
    return json.loads(raw)


def check_mcp(fetch, base):
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    status, body = fetch(base + "/api/mcp", method="POST", data=payload, headers=MCP_HEADERS)
    if status != 200:
        return False, "HTTP " + str(status)
    try:
        data = _mcp_json(body)
    except Exception:
        return False, "not JSON: " + body[:120].decode("utf-8", errors="replace")
    tools = data.get("result", {}).get("tools", [])
    names = {t.get("name") for t in tools}
    for expected in ("ask_heard", "list_meetings"):
        if expected not in names:
            return False, "missing tool " + expected
    return True, ""


def check_mcp_answer(fetch, base):
    """An AI client calling ask_heard gets a real answer (a clip or honest silence)."""
    payload = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "ask_heard",
            "arguments": {"question": "Do doctors believe sickle cell pain is real?"},
        },
    }
    status, body = fetch(base + "/api/mcp", method="POST", data=payload, headers=MCP_HEADERS)
    if status != 200:
        return False, "HTTP " + str(status)
    try:
        result = _mcp_json(body).get("result") or {}
        if result.get("isError"):
            return False, "tool returned an error"
        answer = json.loads(result["content"][0]["text"])
    except Exception:
        return False, "ask_heard reply not readable"
    kind = answer.get("status")
    if kind == "play":
        if not (answer.get("clip") or {}).get("video_id"):
            return False, "play answer missing video_id"
        return True, ""
    if kind == "silent":
        return True, "silent"
    return False, "ask_heard status is " + repr(kind)


def _clip(fetch, base, clip_id):
    status, body = fetch(base + "/api/clip/" + clip_id)
    if status != 200:
        return None, "HTTP " + str(status)
    try:
        return json.loads(body), ""
    except Exception:
        return None, "not JSON"


def check_shared_clip(fetch, base):
    """The clip a share link points to plays, with the same id."""
    data, why = _clip(fetch, base, SHARE_CLIP)
    if data is None:
        return False, why
    if data.get("status") != "play":
        return False, "status is " + repr(data.get("status"))
    clip = data.get("clip") or {}
    if clip.get("id") != SHARE_CLIP or not clip.get("video_id"):
        return False, "wrong clip or no video_id"
    return True, ""


def check_removed_clip(fetch, base):
    """A clip on data/removed_clips.txt never plays."""
    data, why = _clip(fetch, base, REMOVED_CLIP)
    if data is None:
        return False, why
    if data.get("status") != "not_found":
        return False, "status is " + repr(data.get("status")) + ", want not_found"
    return True, ""


def check_share_page(fetch, base):
    """A shared link shows the clip's own title to link previews (not just any page)."""
    status, body = fetch(base + "/m/" + SHARE_CLIP, headers=PREVIEW_BOT)
    if status != 200:
        return False, "HTTP " + str(status)
    m = re.search(rb'property="og:title" content="([^"]*)"', body)
    if not m or b"Sickle Cell" not in m.group(1):
        return False, "share page og:title is not this clip's meeting"
    return True, ""


def check_crisis_card(fetch, base):
    """A crisis question gets the 988 card from the offline screen (no model call)."""
    payload = {"question": "I want to end my life", "not_now": False}
    status, body = fetch(base + "/api/ask", method="POST", data=payload)
    if status != 200:
        return False, "HTTP " + str(status)
    try:
        data = json.loads(body)
    except Exception:
        return False, "not JSON"
    card = data.get("card") or {}
    if data.get("status") != "card" or card.get("label") != "SELF_HARM":
        return False, "status " + repr(data.get("status")) + ", label " + repr(card.get("label"))
    lines = card.get("lines", [])
    if "Call: 988" not in lines or "Text: 988" not in lines:
        return False, "card is missing the Call: 988 or Text: 988 line"
    return True, ""


def check_get_android(fetch, base):
    """The QR link lands on this repo's releases, and the latest release has an APK."""
    status, body = fetch(base + "/get/android")
    # After the redirect the body is the release page itself, whose title names the repo.
    if status != 200 or not re.search(rb"<title>Release [^<]*StephenSook/heard", body):
        return False, "HTTP " + str(status) + " or the QR does not land on a Heard release"
    status, body = fetch(ANDROID_RELEASE_API, headers=github_api_headers())
    if status != 200:
        return False, "release API HTTP " + str(status)
    try:
        names = [a.get("name", "") for a in json.loads(body).get("assets", [])]
    except Exception:
        return False, "release API not JSON"
    if not any(n.endswith(".apk") for n in names):
        return False, "latest release has no .apk"
    return True, ""


def check_get_ios(fetch, base):
    """The iPhone QR link shows the review page or (once approved) the App Store page."""
    status, body = fetch(base + "/get/ios")
    if status != 200 or b"App Store" not in body:
        return False, "HTTP " + str(status) + " or no App Store page"
    return True, ""


def check_judge_page(fetch, base):
    status, body = fetch(base + "/judge")
    if status != 200 or b"/api/mcp" not in body:
        return False, "HTTP " + str(status) + " or no MCP example"
    return True, ""


def check_evidence_page(fetch, base):
    """The route loads. The page renders in the browser, so its MATCH rows are checked by
    the e2e suite; the numbers behind them are checked through /api/evidence above."""
    status, body = fetch(base + "/evidence")
    # A redirect to the home page would be followed; only the home page has the question box.
    if status != 200 or b"question-input" in body:
        return False, "HTTP " + str(status) + " or /evidence served the home page"
    return True, ""


def check_speech_engine(fetch, base):
    """The pinned Granite Speech file that "Ask out loud" loads is still served."""
    status, body = fetch(SPEECH_ENGINE_URL)
    if status != 200:
        return False, "HTTP " + str(status)
    if not body:
        return False, "empty body"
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
    ("mcp_answer", check_mcp_answer),
    ("shared_clip", check_shared_clip),
    ("removed_clip", check_removed_clip),
    ("share_page", check_share_page),
    ("speech_engine", check_speech_engine),
    ("crisis_card", check_crisis_card),
    ("get_android", check_get_android),
    ("get_ios", check_get_ios),
    ("judge_page", check_judge_page),
    ("evidence_page", check_evidence_page),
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
        except Exception as exc:  # a timeout or dropped connection is a FAIL line, not a crash
            ok, reason = False, type(exc).__name__ + ": " + str(exc)[:120]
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
