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
                },
            },
        ),
        base + "/api/ask": (
            200,
            {
                "status": "play",
                "label": "One person's experience. FDA patient meeting on Sickle Cell Disease (SCD), February 7, 2014, transcript page 239, line 10",
                "source_url": "https://example.org/transcript.pdf",
                "clip": {"video_id": "abc123"},
            },
        ),
        base + "/api/mcp": (
            200,
            {
                "result": {
                    "tools": [
                        {"name": "ask_heard"},
                        {"name": "list_meetings"},
                    ]
                }
            },
        ),
    }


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


def test_fewer_than_6_checks_exits_1(monkeypatch):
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
