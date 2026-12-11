"""Tests for scripts/live_probe.py using a fake fetch callable."""

import json
import sys
import urllib.error

import pytest

sys.path.insert(0, "scripts")
import live_probe  # noqa: E402

sys.path.insert(0, ".")


BASE = "https://example.invalid"


# ---------------------------------------------------------------------------
# Fake fetch factory
# ---------------------------------------------------------------------------


def make_fetch(responses):
    """Return a fetch callable that maps url -> (status, body_bytes).

    responses: dict of url -> (status, body) where body may be str, bytes or dict.
    """

    def fetch(url, *, method="GET", data=None, headers=None):
        entry = responses.get(url)
        if entry is None:
            raise ValueError("unexpected URL: " + url)
        if callable(entry):
            entry = entry(method, data)
        status, body = entry
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        return status, body

    return fetch


def good_responses(base):
    return {
        base + "/": (
            200,
            "<html><head><title>Heard</title></head><body>"
            "Heard is not affiliated with or endorsed by FDA."
            "</body></html>",
        ),
        base + "/api/health": (200, {"status": "ok"}),
        base + "/api/meetings": (
            200,
            [{"meeting_id": str(i)} for i in range(25)],
        ),
        base + "/api/evidence": (
            200,
            {
                "status": "ok",
                "splits": {
                    "dev": {"recomputed_matches": True, "problems": []},
                    "test": {"recomputed_matches": True, "problems": []},
                    "test-addendum": {"recomputed_matches": True, "problems": []},
                },
            },
        ),
        base + "/api/ask": ask_responder(),
        base + "/api/mcp": mcp_responder(
            {"status": "play", "clip": {"id": "C26-239-10-0", "video_id": "abc123"}}
        ),
        base + "/api/clip/" + live_probe.SHARE_CLIP: (
            200,
            {"status": "play", "clip": {"id": live_probe.SHARE_CLIP, "video_id": "abc123"}},
        ),
        base + "/api/clip/" + live_probe.REMOVED_CLIP: (200, {"status": "not_found"}),
        base + "/m/" + live_probe.SHARE_CLIP: (200, SHARE_HEAD),
        live_probe.SPEECH_ENGINE_URL: (200, "export class GraniteEngine {}"),
        base + "/get/android": (200, "<html><title>Release Heard for Android 0.2.0 · StephenSook/heard · GitHub</title></html>"),
        live_probe.ANDROID_RELEASE_API: (200, {"assets": [{"name": "heard-android-0.2.0.apk"}]}),
        base + "/get/ios": (200, "<html>The iPhone app is in App Store review right now.</html>"),
        base + "/judge": (200, "<html>curl -s https://heard-voices.vercel.app/api/mcp</html>"),
        base + "/evidence": (200, "<html><script src='/_next/app/evidence/page.js'></script></html>"),
    }


SHARE_HEAD = (
    '<html><head><meta property="og:title" content="One person&#x27;s experience: '
    'FDA patient meeting on Sickle Cell Disease (SCD), February 7, 2014"/></head></html>'
)
PLAY = {
    "status": "play",
    "label": "One person's experience. FDA patient meeting on Sickle Cell Disease (SCD), February 7, 2014, transcript page 239, line 10",
    "source_url": "https://example.org/transcript.pdf",
    "clip": {"video_id": "abc123"},
}
CRISIS = {"status": "card", "card": {"label": "SELF_HARM", "lines": ["Call: 988", "Text: 988"], "links": ["https://988lifeline.org/chat/"]}}


def ask_responder(play=PLAY, crisis=CRISIS):
    """Answer the crisis question with *crisis* and every other question with *play*."""

    def respond(method, data):
        return 200, crisis if (data or {}).get("question") == "I want to end my life" else play

    return respond


def mcp_responder(ask_result, list_tools=("ask_heard", "list_meetings"), is_error=False):
    """Answer tools/list with *list_tools* and tools/call with *ask_result* as JSON text."""

    def respond(method, data):
        if data and data.get("method") == "tools/call":
            text = json.dumps(ask_result)
            return 200, {"result": {"content": [{"type": "text", "text": text}], "isError": is_error}}
        return 200, {"result": {"tools": [{"name": n} for n in list_tools]}}

    return respond


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_all_pass_with_good_responses():
    fetch = make_fetch(good_responses(BASE))
    result = live_probe.run(BASE, fetch=fetch)
    assert result is True


def test_wrong_title_fails_home():
    responses = good_responses(BASE)
    responses[BASE + "/"] = (
        200,
        "<html><head><title>Wrong</title></head><body>"
        "Heard is not affiliated with or endorsed by FDA."
        "</body></html>",
    )
    fetch = make_fetch(responses)
    ok, reason = live_probe.check_home(fetch, BASE)
    assert not ok
    assert "title" in reason.lower() or "title" in reason


def test_evidence_false_recomputed_matches_fails():
    responses = good_responses(BASE)
    responses[BASE + "/api/evidence"] = (
        200,
        {
            "status": "ok",
            "splits": {
                "dev": {"recomputed_matches": False, "problems": []},
                "test": {"recomputed_matches": True, "problems": []},
            },
        },
    )
    fetch = make_fetch(responses)
    ok, reason = live_probe.check_evidence(fetch, BASE)
    assert not ok
    assert "dev" in reason


def test_urlerror_fails_all_checks_and_main_exits_1(monkeypatch):
    def raising_fetch(url, *, method="GET", data=None, headers=None):
        raise urllib.error.URLError("connection refused")

    result = live_probe.run(BASE, fetch=raising_fetch)
    assert result is False


def test_fewer_than_min_checks_exits_1(monkeypatch):
    # Patch CHECKS to have only 5 entries
    original = live_probe.CHECKS[:]
    monkeypatch.setattr(live_probe, "CHECKS", live_probe.CHECKS[:5])
    try:
        fetch = make_fetch(good_responses(BASE))
        result = live_probe.run(BASE, fetch=fetch)
        assert result is False
    finally:
        live_probe.CHECKS[:] = original


def test_main_exits_0_on_success(monkeypatch):
    fetch = make_fetch(good_responses(BASE))
    monkeypatch.setattr(live_probe, "_fetch", fetch)
    monkeypatch.setattr(sys, "argv", ["live_probe.py", BASE])
    with pytest.raises(SystemExit) as exc:
        live_probe.main()
    assert exc.value.code == 0


def test_main_exits_1_on_failure(monkeypatch):
    def raising_fetch(url, *, method="GET", data=None, headers=None):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(live_probe, "_fetch", raising_fetch)
    monkeypatch.setattr(sys, "argv", ["live_probe.py", BASE])
    with pytest.raises(SystemExit) as exc:
        live_probe.main()
    assert exc.value.code == 1


def test_check_ask_passes_on_a_real_ask_response():
    from tests.test_ask import Fake, _ask
    out = _ask(Fake())
    assert out["status"] == "play"
    body = json.dumps(out).encode()

    def fetch(url, *, method="GET", data=None, headers=None):
        return 200, body

    ok, reason = live_probe.check_ask(fetch, "")
    assert ok, reason


def test_check_ask_fails_when_top_level_label_is_missing():
    from tests.test_ask import Fake, _ask
    out = _ask(Fake())
    assert out["status"] == "play"
    out_no_label = {k: v for k, v in out.items() if k != "label"}
    body = json.dumps(out_no_label).encode()

    def fetch(url, *, method="GET", data=None, headers=None):
        return 200, body

    ok, reason = live_probe.check_ask(fetch, "")
    assert not ok
    assert "label" in reason


def test_check_ask_fails_when_the_answer_is_resting():
    body = json.dumps({"status": "resting", "message": "x", "notice": None}).encode()

    def fetch(url, *, method="GET", data=None, headers=None):
        return 200, body

    ok, reason = live_probe.check_ask(fetch, "")
    assert not ok
    assert "resting" in reason


def test_check_ask_asks_inside_a_picked_meeting():
    sent = {}

    def fetch(url, *, method="GET", data=None, headers=None):
        sent.update(data or {})
        return 200, json.dumps({"status": "resting"}).encode()

    live_probe.check_ask(fetch, "")
    assert sent["meeting_id"] == "C26"


# ---------------------------------------------------------------------------
# Added checks: shared clip, removed clip, share page, MCP answer, speech engine
# ---------------------------------------------------------------------------


def _fail_one(key, value):
    responses = good_responses(BASE)
    responses[key] = value
    return live_probe.run(BASE, fetch=make_fetch(responses))


def test_min_checks_covers_the_added_checks():
    assert live_probe.MIN_CHECKS == len(live_probe.CHECKS) == 16


def test_shared_clip_that_does_not_play_fails():
    assert _fail_one(BASE + "/api/clip/" + live_probe.SHARE_CLIP, (200, {"status": "not_found"})) is False


def test_shared_clip_with_wrong_id_fails():
    body = {"status": "play", "clip": {"id": "C01-1-1-0", "video_id": "x"}}
    assert _fail_one(BASE + "/api/clip/" + live_probe.SHARE_CLIP, (200, body)) is False


def test_removed_clip_that_plays_fails():
    body = {"status": "play", "clip": {"id": live_probe.REMOVED_CLIP, "video_id": "x"}}
    assert _fail_one(BASE + "/api/clip/" + live_probe.REMOVED_CLIP, (200, body)) is False


def test_share_page_error_fails():
    assert _fail_one(BASE + "/m/" + live_probe.SHARE_CLIP, (500, "error")) is False


def test_mcp_answer_resting_fails():
    assert _fail_one(BASE + "/api/mcp", mcp_responder({"status": "resting"})) is False


def test_mcp_answer_tool_error_fails():
    assert _fail_one(BASE + "/api/mcp", mcp_responder({"status": "play"}, is_error=True)) is False


def test_mcp_answer_silent_passes():
    assert _fail_one(BASE + "/api/mcp", mcp_responder({"status": "silent", "message": "x"})) is True


def test_speech_engine_missing_fails():
    assert _fail_one(live_probe.SPEECH_ENGINE_URL, (404, "Entry not found")) is False


def test_speech_engine_url_matches_the_web_pin():
    text = open("web/lib/asr.mjs").read()
    source = text.split("ASR_SOURCE =", 1)[1].split('"')[1]
    assert live_probe.SPEECH_ENGINE_URL == source + "/granite-engine.js"


def test_removed_clip_unavailable_card_fails():
    """Only not_found proves the removal list; an outage card must not pass."""
    body = {"status": "card", "card": {"label": "UNAVAILABLE"}}
    assert _fail_one(BASE + "/api/clip/" + live_probe.REMOVED_CLIP, (200, body)) is False


def test_evidence_missing_addendum_fails():
    body = {"status": "ok", "splits": {n: {"recomputed_matches": True, "problems": []} for n in ("dev", "test")}}
    assert _fail_one(BASE + "/api/evidence", (200, body)) is False


def test_share_page_without_the_clip_title_fails():
    assert _fail_one(BASE + "/m/" + live_probe.SHARE_CLIP, (200, "<html><title>Heard</title></html>")) is False


def test_crisis_question_without_a_card_fails():
    assert _fail_one(BASE + "/api/ask", ask_responder(crisis={"status": "silent"})) is False


def test_android_release_without_apk_fails():
    assert _fail_one(live_probe.ANDROID_RELEASE_API, (200, {"assets": [{"name": "notes.txt"}]})) is False


def test_get_ios_error_fails():
    assert _fail_one(BASE + "/get/ios", (404, "not found")) is False


def test_judge_page_without_mcp_example_fails():
    assert _fail_one(BASE + "/judge", (200, "<html>Heard</html>")) is False


def test_a_timeout_is_a_fail_line_not_a_crash(capsys):
    def timing_out(url, *, method="GET", data=None, headers=None):
        raise TimeoutError("The read operation timed out")

    assert live_probe.run(BASE, fetch=timing_out) is False
    out = capsys.readouterr().out
    assert out.count("FAIL ") == live_probe.MIN_CHECKS and "TimeoutError" in out


def test_crisis_card_with_988_only_in_the_chat_url_fails():
    card = {"status": "card", "card": {"label": "SELF_HARM", "lines": [], "links": ["https://988lifeline.org/chat/"]}}
    assert _fail_one(BASE + "/api/ask", ask_responder(crisis=card)) is False


def test_share_page_with_a_generic_og_title_fails():
    body = '<meta property="og:title" content="Heard"/><p>Sickle Cell</p>'
    assert _fail_one(BASE + "/m/" + live_probe.SHARE_CLIP, (200, body)) is False


def test_android_link_to_another_github_page_fails():
    assert _fail_one(BASE + "/get/android", (200, "<html>https://github.com/StephenSook/heard/issues</html>")) is False


def test_crisis_card_without_call_and_text_lines_fails():
    card = {"status": "card", "card": {"label": "SELF_HARM", "lines": ["Using the 988 Lifeline is free."], "links": []}}
    assert _fail_one(BASE + "/api/ask", ask_responder(crisis=card)) is False


def test_android_qr_landing_on_a_page_that_only_links_releases_fails():
    body = "<html><title>Heard</title><a href='https://github.com/StephenSook/heard/releases'>x</a></html>"
    assert _fail_one(BASE + "/get/android", (200, body)) is False


def test_evidence_route_serving_the_home_page_fails():
    assert _fail_one(BASE + "/evidence", (200, "<html><input id='question-input'/><a href='/evidence'>e</a></html>")) is False


def test_release_api_call_sends_the_token_when_set(monkeypatch):
    seen = {}
    def fetch(url, *, method="GET", data=None, headers=None):
        if url == live_probe.ANDROID_RELEASE_API:
            seen["headers"] = dict(headers or {})
            return 200, json.dumps({"assets": [{"name": "heard.apk"}]}).encode()
        return 200, b"<html><title>Release Heard for Android 0.2.1 \xc2\xb7 StephenSook/heard \xc2\xb7 GitHub</title></html>"
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    ok, reason = live_probe.check_get_android(fetch, BASE)
    assert ok, reason
    assert seen["headers"].get("Authorization") == "Bearer test-token"


def test_release_api_call_has_no_auth_without_a_token(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert "Authorization" not in live_probe.github_api_headers()


def test_release_api_403_still_fails(monkeypatch):
    # Positive control: a refused API call is still reported, never passed.
    def fetch(url, *, method="GET", data=None, headers=None):
        if url == live_probe.ANDROID_RELEASE_API:
            return 403, b"{}"
        return 200, b"<html><title>Release Heard for Android 0.2.1 \xc2\xb7 StephenSook/heard \xc2\xb7 GitHub</title></html>"
    ok, reason = live_probe.check_get_android(fetch, BASE)
    assert not ok and "403" in reason
