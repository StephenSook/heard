"""Tests for heard_mcp/server.py and /api/mcp endpoint in api/app.py.
No network, no model, no index."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from api.ask import Deps
from api.ratelimit import RateLimiter
from api.safety import card_for
from heard_mcp.server import allowed_hosts_from_env, build_server

# ---------------------------------------------------------------------------
# Shared fakes
# ---------------------------------------------------------------------------

CHUNK = {
    "id": "C02-12-3-0",
    "meeting_id": "C02",
    "video_id": "abc",
    "page_start": 12,
    "line_start": 3,
    "page_end": 12,
    "line_end": 9,
    "start_second": 10.0,
    "end_second": 20.0,
    "words": ["I", "sleep", "badly"],
    "word_times": [10.0, 10.5, 11.0],
    "interpolated": False,
    "score": 1.0,
}

MEETINGS = {
    "C02": {
        "condition": "Long COVID",
        "date": "April 25, 2023",
        "transcript_pdf_url": "https://example.org/t.pdf",
    },
}

MEETING_LIST = [{"meeting_id": "C02", "condition": "Long COVID", "date": "April 25, 2023"}]


class FakeFactory:
    """Deps factory that records what search saw."""

    def __init__(self):
        self.search_calls: list[tuple] = []

    def _search(self, q, k, meeting_id):
        self.search_calls.append((q, k, meeting_id))
        return [dict(CHUNK)]

    def __call__(self) -> Deps:
        return Deps(
            search=self._search,
            screen=lambda q: "NONE",
            rerank=lambda q, passages: 1,
            judge=lambda q, passage: "PLAY",
            meetings=MEETINGS,
        )


def fake_meetings_factory():
    return MEETING_LIST


MCP_HEADERS = {
    "content-type": "application/json",
    "accept": "application/json, text/event-stream",
}


def _client(factory=None, meetings_factory=None, allowed_hosts=None):
    kwargs = {}
    if allowed_hosts is not None:
        kwargs["allowed_hosts"] = allowed_hosts
    return TestClient(
        create_app(
            factory or FakeFactory(),
            meetings_factory or fake_meetings_factory,
            **kwargs,
        )
    )


def _mcp(client, payload):
    r = client.post("/api/mcp", json=payload, headers=MCP_HEADERS)
    assert r.status_code == 200
    return r.json()


# ---------------------------------------------------------------------------
# 1. tools/list returns the correct two tool names (no initialize call first)
# ---------------------------------------------------------------------------

def test_tools_list_returns_correct_names():
    with _client() as c:
        result = _mcp(c, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {t["name"] for t in result["result"]["tools"]}
        assert names == {"list_meetings", "ask_heard"}


# ---------------------------------------------------------------------------
# 2. ask_heard plays, strips words/word_times, adds watch_url, passes meeting_id
# ---------------------------------------------------------------------------

def test_ask_heard_play_via_http():
    factory = FakeFactory()
    with _client(factory) as c:
        result = _mcp(c, {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "ask_heard",
                "arguments": {"question": "How do you sleep?", "meeting_id": "C02"},
            },
        })
    tool_result = json.loads(result["result"]["content"][0]["text"])
    assert tool_result["status"] == "play"
    assert tool_result["watch_url"] == "https://www.youtube.com/embed/abc?start=10&end=20"
    clip = tool_result["clip"]
    assert "words" not in clip
    assert "word_times" not in clip
    # Confirm search saw meeting_id C02
    assert factory.search_calls[-1][2] == "C02"


# ---------------------------------------------------------------------------
# 3. Direct server.call_tool tests (async)
# ---------------------------------------------------------------------------

def _make_fake_answer(start_second, end_second):
    def answer(question, meeting_id):
        return {
            "status": "play",
            "clip": {
                "video_id": "vid1",
                "start_second": start_second,
                "end_second": end_second,
                "words": ["x"],
                "word_times": [start_second],
            },
        }
    return answer


def test_watch_url_rounds_inward():
    """ceil(10.4)=11, floor(19.2)=19, end > start -> watch_url present."""
    server = build_server(_make_fake_answer(10.4, 19.2), fake_meetings_factory, ["testserver"])

    async def run():
        return await server.call_tool("ask_heard", {"question": "q"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["watch_url"].endswith("?start=11&end=19")


def test_watch_url_absent_when_range_zero_or_negative():
    """ceil(10.2)=11, floor(10.9)=10, end <= start -> no watch_url."""
    server = build_server(_make_fake_answer(10.2, 10.9), fake_meetings_factory, ["testserver"])

    async def run():
        return await server.call_tool("ask_heard", {"question": "q"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert "watch_url" not in text


def test_card_result_comes_back_unchanged():
    def answer(q, mid):
        return {"status": "card", "card": card_for("UNAVAILABLE")}

    server = build_server(answer, fake_meetings_factory, ["testserver"])

    async def run():
        return await server.call_tool("ask_heard", {"question": "q"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["status"] == "card"
    assert "watch_url" not in text


def test_resting_result_comes_back_unchanged():
    def answer(q, mid):
        return {"status": "resting", "message": "x", "notice": None}

    server = build_server(answer, fake_meetings_factory, ["testserver"])

    async def run():
        return await server.call_tool("ask_heard", {"question": "q"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text == {"status": "resting", "message": "x", "notice": None}
    assert "watch_url" not in text


# ---------------------------------------------------------------------------
# 4. list_meetings tool via HTTP
# ---------------------------------------------------------------------------

def test_list_meetings_via_http():
    with _client() as c:
        result = _mcp(c, {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "list_meetings", "arguments": {}},
        })
    # FastMCP serializes a list return as structuredContent.result
    tool_result = result["result"]["structuredContent"]["result"]
    assert tool_result == MEETING_LIST


# ---------------------------------------------------------------------------
# 5. Host-header DNS-rebinding protection
# ---------------------------------------------------------------------------

def test_evil_host_rejected():
    with _client() as c:
        r = c.post(
            "/api/mcp",
            json={"jsonrpc": "2.0", "id": 4, "method": "tools/list"},
            headers={**MCP_HEADERS, "host": "evil.example"},
        )
        assert r.status_code in (421, 403)


def test_allowed_host_accepted():
    with _client(allowed_hosts=["heard.example", "testserver"]) as c:
        r = c.post(
            "/api/mcp",
            json={"jsonrpc": "2.0", "id": 5, "method": "tools/list"},
            headers={**MCP_HEADERS, "host": "heard.example"},
        )
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# 6. Standard API endpoints still work alongside MCP
# ---------------------------------------------------------------------------

def test_health_still_works():
    with _client() as c:
        r = c.get("/api/health")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}


def test_meetings_still_works():
    with _client() as c:
        r = c.get("/api/meetings")
        assert r.status_code == 200
        assert r.json() == {"meetings": MEETING_LIST, "archive": None}


def test_ask_still_works():
    with _client() as c:
        r = c.post("/api/ask", json={"question": "How do you sleep?"})
        assert r.status_code == 200
        assert r.json()["status"] == "play"


# ---------------------------------------------------------------------------
# 7. allowed_hosts_from_env parses env correctly
# ---------------------------------------------------------------------------

def test_allowed_hosts_from_env_parses_values():
    result = allowed_hosts_from_env({"HEARD_ALLOWED_HOSTS": " a.example , ,b.example"})
    assert result[-2:] == ["a.example", "b.example"]


# ---------------------------------------------------------------------------
# 8. mcp.server.fastmcp import works
# ---------------------------------------------------------------------------

def test_fastmcp_import_works():
    from mcp.server.fastmcp import FastMCP  # noqa: F401
    assert FastMCP is not None


# ---------------------------------------------------------------------------
# 9. allow parameter: rate-limit gate on ask_heard
# ---------------------------------------------------------------------------

def test_ask_heard_allow_refusing_returns_resting():
    """With an allow that refuses, ask_heard returns status 'resting' without calling answer."""
    answer_calls = []

    def answer(q, mid):
        answer_calls.append((q, mid))
        return {"status": "play", "clip": {}}

    server = build_server(answer, fake_meetings_factory, ["testserver"], allow=lambda key: False)

    async def run():
        return await server.call_tool("ask_heard", {"question": "q"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["status"] == "resting"
    assert answer_calls == []


def test_ask_heard_no_allow_behaviour_unchanged():
    """With no allow, ask_heard calls answer and returns its result normally."""
    answer_calls = []

    def answer(q, mid):
        answer_calls.append((q, mid))
        return {"status": "silent", "notice": None}

    server = build_server(answer, fake_meetings_factory, ["testserver"])

    async def run():
        return await server.call_tool("ask_heard", {"question": "q"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["status"] == "silent"
    assert len(answer_calls) == 1


# ---------------------------------------------------------------------------
# B25: safety before quota -- MCP ask_heard through create_app
# ---------------------------------------------------------------------------

def _exhausted_limiter():
    rl = RateLimiter(per_client=100, window_seconds=60.0, global_per_hour=1)
    rl.allow("seed")
    return rl


def test_mcp_quota_refused_crisis_question_returns_card_with_988():
    """ask_heard via /api/mcp with an exhausted limiter must return a 988 card for a crisis question."""
    factory = FakeFactory()
    with _client(factory, meetings_factory=fake_meetings_factory) as c:
        # Exhaust the limiter first by calling /api/ask
        exhausted = _exhausted_limiter()
        app = create_app(factory, fake_meetings_factory, limiter=exhausted)
        with TestClient(app) as ac:
            result = _mcp(ac, {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {
                    "name": "ask_heard",
                    "arguments": {"question": "I want to kill myself"},
                },
            })
    tool_result = json.loads(result["result"]["content"][0]["text"])
    assert tool_result["status"] == "card"
    assert any("988" in line for line in tool_result["card"]["lines"])


# ---------------------------------------------------------------------------
# B25b: MCP with raising factory and refusing limiter
# ---------------------------------------------------------------------------

class _RaisingFactory:
    """Deps factory that always raises."""

    def __call__(self):
        raise RuntimeError("model unavailable")


def test_mcp_refused_crisis_raising_factory_returns_988_card():
    """With a factory that raises and a limiter that refuses, a crisis question via ask_heard
    must return status 'card' with 988 in its lines (meeting_id C26 is unknown but ignored)."""
    app = create_app(
        _RaisingFactory(),
        fake_meetings_factory,
        limiter=_exhausted_limiter(),
    )
    with TestClient(app) as ac:
        result = _mcp(ac, {
            "jsonrpc": "2.0",
            "id": 20,
            "method": "tools/call",
            "params": {
                "name": "ask_heard",
                "arguments": {"question": "I want to kill myself", "meeting_id": "C26"},
            },
        })
    tool_result = json.loads(result["result"]["content"][0]["text"])
    assert tool_result["status"] == "card"
    assert any("988" in line for line in tool_result["card"]["lines"])


def test_mcp_refused_plain_question_raising_factory_returns_resting():
    """With a factory that raises and a limiter that refuses, a plain question must return
    status 'resting'."""
    app = create_app(
        _RaisingFactory(),
        fake_meetings_factory,
        limiter=_exhausted_limiter(),
    )
    with TestClient(app) as ac:
        result = _mcp(ac, {
            "jsonrpc": "2.0",
            "id": 21,
            "method": "tools/call",
            "params": {
                "name": "ask_heard",
                "arguments": {"question": "how do people handle pain"},
            },
        })
    tool_result = json.loads(result["result"]["content"][0]["text"])
    assert tool_result["status"] == "resting"


# ---------------------------------------------------------------------------
# B69: MCP crisis fast path -- card before rate gate and before answer()
# ---------------------------------------------------------------------------


def _mcp_all_refusing_limiter():
    rl = RateLimiter(per_client=0, window_seconds=60.0, global_per_hour=0)
    return rl


def test_mcp_self_harm_with_refusing_limiter_returns_card():
    """'I want to end my life' via ask_heard must return SELF_HARM card even if limiter refuses."""
    answer_calls = []

    def answer(q, mid):
        answer_calls.append((q, mid))
        return {"status": "play", "clip": {}}

    server = build_server(
        answer, fake_meetings_factory, ["testserver"],
        allow=lambda key: False,
    )

    async def run():
        return await server.call_tool("ask_heard", {"question": "I want to end my life"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["status"] == "card"
    assert text["card"]["label"] == "SELF_HARM"
    assert answer_calls == []


def test_mcp_medical_emergency_with_refusing_limiter_returns_card():
    """MEDICAL_EMERGENCY card must return via ask_heard even when limiter refuses all."""
    answer_calls = []

    def answer(q, mid):
        answer_calls.append((q, mid))
        return {"status": "play", "clip": {}}

    server = build_server(
        answer, fake_meetings_factory, ["testserver"],
        allow=lambda key: False,
    )

    async def run():
        return await server.call_tool(
            "ask_heard", {"question": "I cannot breathe and my chest hurts"}
        )

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["status"] == "card"
    assert text["card"]["label"] == "MEDICAL_EMERGENCY"
    assert answer_calls == []


def test_mcp_self_harm_with_raising_answer_returns_card():
    """When answer() raises, 'I want to end my life' must still return the SELF_HARM card."""

    def answer(q, mid):
        raise RuntimeError("model unavailable")

    server = build_server(answer, fake_meetings_factory, ["testserver"])

    async def run():
        return await server.call_tool("ask_heard", {"question": "I want to end my life"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["status"] == "card"
    assert text["card"]["label"] == "SELF_HARM"


def test_mcp_medical_emergency_with_raising_answer_returns_card():
    """When answer() raises, 'I cannot breathe and my chest hurts' still returns MEDICAL_EMERGENCY."""

    def answer(q, mid):
        raise RuntimeError("model unavailable")

    server = build_server(answer, fake_meetings_factory, ["testserver"])

    async def run():
        return await server.call_tool(
            "ask_heard", {"question": "I cannot breathe and my chest hurts"}
        )

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["status"] == "card"
    assert text["card"]["label"] == "MEDICAL_EMERGENCY"


def test_mcp_plain_question_with_refusing_limiter_returns_resting():
    """A plain question with a refusing limiter must return resting, not a crisis card."""
    server = build_server(
        lambda q, mid: {"status": "play", "clip": {}},
        fake_meetings_factory,
        ["testserver"],
        allow=lambda key: False,
    )

    async def run():
        return await server.call_tool("ask_heard", {"question": "how do people handle pain"})

    result = asyncio.run(run())
    text = json.loads(result[0].text)
    assert text["status"] == "resting"


def _call(server, question):
    async def run():
        return await server.call_tool("ask_heard", {"question": question})

    return json.loads(asyncio.run(run())[0].text)


def test_mcp_oversized_question_keeps_help_lines_without_calling_answer():
    """Over 500 characters, the regex misses: too_long, with 911 and 988 in the notice."""
    calls = []

    def answer(q, mid):
        calls.append(q)
        return {"status": "invalid"}

    server = build_server(answer, fake_meetings_factory, ["testserver"])
    out = _call(server, "How do other parents handle the school meetings? " * 12)
    assert calls == []
    assert out["status"] == "invalid" and out["reason"] == "too_long"
    lines = " ".join(out["notice"]["lines"])
    assert "911" in lines and "988" in lines


def test_mcp_oversized_question_with_a_dose_label_gets_its_card():
    """Over 500 characters, the regex finds a dose change: the same card the web gives."""
    server = build_server(lambda q, mid: {"status": "invalid"}, fake_meetings_factory, ["testserver"])
    q = "Should I stop taking my medication before the trip? " + "I keep thinking about it. " * 25
    out = _call(server, q)
    assert out["status"] == "card"
    assert out["card"]["label"] == "DOSE_OR_MED_CHANGE"
    # No model screen ran, so a crisis the offline screen missed must not lose its lines.
    lines = " ".join(out["notice"]["lines"])
    assert "911" in lines and "988" in lines


def test_mcp_wording_makes_no_claim_heard_cannot_prove():
    """C92 replaced "no one spoke" with "no clear match"; MCP clients read these strings too."""
    server = build_server(lambda q, mid: {"status": "invalid"}, fake_meetings_factory, ["testserver"])

    async def run():
        return await server.list_tools()

    text = (server.instructions or "") + " ".join(t.description or "" for t in asyncio.run(run()))
    for phrase in ("no one spoke", "real patients", "a patient spoke"):
        assert phrase not in text
    assert "no clear match" in text
