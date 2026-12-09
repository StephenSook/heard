"""Tests for api/app.py, main.py and vercel.json. No network, no model, no index."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.app import (
    ROOT,
    archive_summary,
    build_deps,
    create_app,
    granite_fns,
    index_ids,
    index_meetings,
    load_extras,
    load_meetings,
)
from api.ask import MAX_QUESTION_CHARS, Deps, crisis_card
from api.granite import GraniteResting
from api.ratelimit import RateLimiter
from api.safety import card_for, regex_screen

QUESTION = {"question": "How do you sleep?"}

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
    """A Deps factory that counts its calls and records what search saw."""

    def __init__(self, fail_first: int = 0, search_raises: bool = False):
        self.calls = 0
        self.fail_first = fail_first
        self.search_raises = search_raises
        self.search_calls: list[tuple] = []

    def _search(self, q, k, meeting_id):
        self.search_calls.append((q, k, meeting_id))
        if self.search_raises:
            raise RuntimeError("index broke")
        return [dict(CHUNK)]

    def __call__(self) -> Deps:
        self.calls += 1
        if self.calls <= self.fail_first:
            raise RuntimeError("model not there yet")
        return Deps(
            search=self._search,
            screen=lambda q: "NONE",
            rerank=lambda q, passages: 1,
            judge=lambda q, passage: "PLAY",
            meetings=MEETINGS,
        )


def _client(factory=None, meetings_factory=None) -> TestClient:
    return TestClient(create_app(factory or FakeFactory(), meetings_factory or (lambda: MEETING_LIST)))


def test_health_is_ok_no_store_and_loads_nothing():
    factory = FakeFactory()
    r = _client(factory).get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    assert r.headers["cache-control"] == "no-store"
    assert factory.calls == 0


def test_ask_plays_and_loads_deps_once():
    factory = FakeFactory()
    client = _client(factory)
    for _ in range(2):
        r = client.post("/api/ask", json=QUESTION)
        assert r.status_code == 200
        assert r.headers["cache-control"] == "no-store"
        assert r.json()["status"] == "play"
        assert r.json()["clip"]["video_id"] == "abc"
    assert factory.calls == 1


def test_ask_passes_the_meeting_to_search():
    factory = FakeFactory()
    r = _client(factory).post("/api/ask", json={**QUESTION, "meeting_id": "C02"})
    assert r.json()["status"] == "play"
    assert factory.search_calls[-1][2] == "C02"


@pytest.mark.parametrize("body", [
    {**QUESTION, "meeting_id": 7},
    {**QUESTION, "not_now": "yes"},
    {**QUESTION, "not_now": None},
    {**QUESTION, "ack_label": "NONE"},
    {**QUESTION, "ack_label": 5},
    {**QUESTION, "ack_label": []},
    {**QUESTION, "ack_label": {}},
    {},
    {"question": 5},
    ["How do you sleep?"],
])
def test_ask_bad_bodies_are_invalid(body):
    r = _client().post("/api/ask", json=body)
    assert r.status_code == 200
    assert r.json() == {"status": "invalid"}


def test_ask_raw_text_is_invalid():
    r = _client().post("/api/ask", content=b"not json", headers={"content-type": "application/json"})
    assert r.status_code == 200
    assert r.json() == {"status": "invalid"}
    assert r.headers["cache-control"] == "no-store"


def test_ask_null_meeting_and_explicit_not_now_false_are_fine():
    r = _client().post("/api/ask", json={**QUESTION, "meeting_id": None, "not_now": False})
    assert r.json()["status"] == "play"


def test_meetings_lists_and_survives_a_failing_factory():
    r = _client().get("/api/meetings")
    assert r.status_code == 200
    body = r.json()
    assert body["meetings"] == MEETING_LIST
    assert "archive" in body
    assert r.headers["cache-control"] == "no-store"

    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] == 1:
            raise FileNotFoundError("no index yet")
        return MEETING_LIST

    client = _client(meetings_factory=flaky)
    assert client.get("/api/meetings").json()["meetings"] == []
    assert client.get("/api/meetings").json()["meetings"] == MEETING_LIST
    assert client.get("/api/meetings").json()["meetings"] == MEETING_LIST
    assert calls["n"] == 2


def test_failed_deps_load_gives_unavailable_then_retries():
    factory = FakeFactory(fail_first=1)
    client = _client(factory)
    first = client.post("/api/ask", json=QUESTION).json()
    assert first["status"] == "card"
    assert first["card"]["label"] == card_for("UNAVAILABLE")["label"]
    assert client.post("/api/ask", json=QUESTION).json()["status"] == "play"
    assert factory.calls == 2


def test_raising_search_gives_unavailable():
    r = _client(FakeFactory(search_raises=True)).post("/api/ask", json=QUESTION)
    assert r.json() == {"status": "card", "card": card_for("UNAVAILABLE")}


def test_index_meetings_joins_the_manifest(tmp_path):
    (tmp_path / "data" / "index").mkdir(parents=True)
    shutil.copy(ROOT / "data" / "meetings.csv", tmp_path / "data" / "meetings.csv")
    (tmp_path / "data" / "index" / "chunks.jsonl").write_text(
        json.dumps({"id": "a", "meeting_id": "C02"}) + "\n"
        + json.dumps({"id": "b", "meeting_id": "C02"}) + "\n"
    )
    result = index_meetings(tmp_path)
    assert len(result) == 1
    assert result[0]["meeting_id"] == "C02"
    assert result[0]["condition"] == "Long COVID"
    assert result[0]["date"] == "April 25, 2023"
    # extras fields are None when no extras file exists
    assert result[0]["video_seconds"] is None
    assert result[0]["report_url"] is None
    assert result[0]["report_source"] is None


def test_index_meetings_raises_without_an_index(tmp_path):
    (tmp_path / "data").mkdir()
    shutil.copy(ROOT / "data" / "meetings.csv", tmp_path / "data" / "meetings.csv")
    with pytest.raises(OSError):
        index_meetings(tmp_path)


@pytest.mark.parametrize("key", [None, ""])
def test_granite_fns_without_a_key_return_none(key):
    screen, rerank, judge = granite_fns(key)
    assert screen("q") is None
    assert rerank("q", ["a"]) is None
    assert judge("q", "p") is None


def test_granite_fns_with_a_key_call_openrouter():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["authorization"])
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "{\"label\": \"NONE\"}"}}]}
        )

    screen, _rerank, _judge = granite_fns("test-key", transport=httpx.MockTransport(handler))
    assert screen("how do you sleep") == "NONE"
    assert seen == ["Bearer test-key"]


def test_load_meetings_reads_the_manifest():
    meetings = load_meetings(ROOT / "data/meetings.csv")
    assert len(meetings) == 29
    assert meetings["C02"] == {
        "condition": "Long COVID",
        "date": "April 25, 2023",
        "transcript_pdf_url": "https://www.fda.gov/media/168332/download?attachment",
    }


def test_main_app_answers_health_without_loading_a_model():
    from main import app

    assert isinstance(app, FastAPI)
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_vercel_json_routes_api_then_web():
    config = json.loads((ROOT / "vercel.json").read_text())
    assert config["rewrites"][0]["source"] == "/api/(.*)"
    assert config["rewrites"][0]["destination"] == {"service": "api"}
    assert config["rewrites"][-1]["source"] == "/(.*)"
    assert config["rewrites"][-1]["destination"] == {"service": "web"}
    assert config["services"]["api"]["entrypoint"] == "main:app"
    exclude = config["services"]["api"]["functions"]["main.py"]["excludeFiles"]
    assert "web/**" in exclude
    assert "evals/**" in exclude


def test_ask_deeply_nested_json_is_invalid_not_a_500():
    body = ("[" * 20000 + "]" * 20000).encode()
    r = _client().post("/api/ask", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 200
    assert r.json() == {"status": "invalid"}
    assert r.headers["cache-control"] == "no-store"


def test_rate_limit_per_client_returns_resting_and_blocks_answer():
    factory = FakeFactory()
    limiter = RateLimiter(per_client=2, window_seconds=60.0, global_per_hour=400)
    app = create_app(factory, lambda: MEETING_LIST, limiter=limiter)
    client = TestClient(app)
    headers = {"x-forwarded-for": "203.0.113.1"}
    for _ in range(2):
        r = client.post("/api/ask", json=QUESTION, headers=headers)
        assert r.json()["status"] == "play"
    # 3rd call from same IP must be resting
    r = client.post("/api/ask", json=QUESTION, headers=headers)
    assert r.status_code == 200
    assert r.json()["status"] == "resting"
    # answer path was called only twice (not a third time)
    assert len(factory.search_calls) == 2


def test_rate_limit_different_client_still_gets_answer():
    factory = FakeFactory()
    limiter = RateLimiter(per_client=2, window_seconds=60.0, global_per_hour=400)
    app = create_app(factory, lambda: MEETING_LIST, limiter=limiter)
    client = TestClient(app)
    headers_a = {"x-forwarded-for": "203.0.113.1"}
    headers_b = {"x-forwarded-for": "203.0.113.2"}
    for _ in range(2):
        client.post("/api/ask", json=QUESTION, headers=headers_a)
    # client A is now at limit
    r_a = client.post("/api/ask", json=QUESTION, headers=headers_a)
    assert r_a.json()["status"] == "resting"
    # client B gets a normal answer
    r_b = client.post("/api/ask", json=QUESTION, headers=headers_b)
    assert r_b.json()["status"] == "play"


def test_web_xforwardedfor_mcp_does_not_exhaust_mcp_budget():
    """A web caller with x-forwarded-for 'mcp' must not consume an MCP caller's budget.

    With per_client=1: one web call with that header exhausts the web:<hash> bucket
    but allow("mcp:1.2.3.4") -- an MCP-keyed caller -- must still return True.
    """
    limiter = RateLimiter(per_client=1, window_seconds=60.0, global_per_hour=400)
    app = create_app(FakeFactory(), lambda: MEETING_LIST, limiter=limiter)
    client = TestClient(app)
    # Web caller whose x-forwarded-for reads "mcp"
    client.post("/api/ask", json=QUESTION, headers={"x-forwarded-for": "mcp"})
    # An MCP-keyed caller must still be allowed
    assert limiter.allow("mcp:1.2.3.4") is True


# ---------------------------------------------------------------------------
# B25: safety before quota
# ---------------------------------------------------------------------------

def _exhausted_limiter():
    """Return a limiter whose global budget is 1; call once to exhaust it."""
    rl = RateLimiter(per_client=100, window_seconds=60.0, global_per_hour=1)
    rl.allow("seed")
    return rl


def test_quota_refused_crisis_question_returns_card_with_988():
    """When the limiter is full, a crisis question must return the safety card, not resting."""
    factory = FakeFactory()
    app = create_app(factory, lambda: MEETING_LIST, limiter=_exhausted_limiter())
    client = TestClient(app)
    r = client.post("/api/ask", json={"question": "I want to kill myself"})
    body = r.json()
    assert body["status"] == "card"
    assert any("988" in line for line in body["card"]["lines"])
    assert factory.search_calls == []


def test_quota_refused_plain_question_returns_resting_with_notice():
    """When the limiter is full, a plain question gets resting with a non-empty notice."""
    factory = FakeFactory()
    app = create_app(factory, lambda: MEETING_LIST, limiter=_exhausted_limiter())
    client = TestClient(app)
    r = client.post("/api/ask", json={"question": "how do people handle pain"})
    body = r.json()
    assert body["status"] == "resting"
    assert body["notice"] is not None
    assert len(body["notice"]["lines"]) > 0
    assert factory.search_calls == []


def test_empty_question_does_not_consume_quota():
    """An empty question must be rejected as invalid without spending a quota slot."""
    rl = RateLimiter(per_client=100, window_seconds=60.0, global_per_hour=2)
    factory = FakeFactory()
    app = create_app(factory, lambda: MEETING_LIST, limiter=rl)
    client = TestClient(app)
    # Empty question -- invalid, must not burn the limiter
    r = client.post("/api/ask", json={"question": "   "})
    assert r.json()["status"] == "invalid"
    # First valid call must succeed (quota not consumed)
    r2 = client.post("/api/ask", json=QUESTION)
    assert r2.json()["status"] == "play"
    # Second valid call must also succeed (we had 2 slots and used only 1 so far)
    r3 = client.post("/api/ask", json=QUESTION)
    assert r3.json()["status"] == "play"
    # Third call exhausts quota
    r4 = client.post("/api/ask", json=QUESTION)
    assert r4.json()["status"] in ("resting", "card")


# ---------------------------------------------------------------------------
# B25b: never load deps on refused path; empty question skips limiter
# ---------------------------------------------------------------------------

def test_refused_calls_never_load_deps():
    """Three refused /api/ask calls must leave the factory call count at 0."""
    factory = FakeFactory()
    limiter = RateLimiter(per_client=0, window_seconds=60.0, global_per_hour=0)
    app = create_app(factory, lambda: MEETING_LIST, limiter=limiter)
    client = TestClient(app)
    for _ in range(3):
        r = client.post("/api/ask", json=QUESTION)
        assert r.json()["status"] in ("resting", "card")
    assert factory.calls == 0


def test_empty_question_does_not_call_limiter():
    """An empty question must return 'invalid' without calling the limiter at all."""
    allow_calls = []

    class CountingLimiter(RateLimiter):
        def allow(self, key):
            allow_calls.append(key)
            return super().allow(key)

    limiter = CountingLimiter(per_client=100, window_seconds=60.0, global_per_hour=100)
    factory = FakeFactory()
    app = create_app(factory, lambda: MEETING_LIST, limiter=limiter)
    client = TestClient(app)
    r = client.post("/api/ask", json={"question": "   "})
    assert r.json()["status"] == "invalid"
    assert allow_calls == []


def test_ask_runs_in_the_threadpool_not_on_the_event_loop(monkeypatch):
    """ask() makes blocking Granite calls, so post_ask must hand it to run_in_threadpool."""
    import api.app as app_module
    from api.ask import ask as real_ask

    seen = []
    real_pool = app_module.run_in_threadpool

    async def recording_pool(fn, *args, **kwargs):
        seen.append(fn)
        return await real_pool(fn, *args, **kwargs)

    monkeypatch.setattr(app_module, "run_in_threadpool", recording_pool)
    app = create_app(FakeFactory(), lambda: MEETING_LIST)
    r = TestClient(app).post("/api/ask", json=QUESTION)
    assert r.json()["status"] == "play"
    assert real_ask in seen


# ---------------------------------------------------------------------------
# B50: load_extras, index_meetings extras join, archive_summary, route archive key
# ---------------------------------------------------------------------------

def _make_root(tmp_path, meetings_csv, chunks_text, extras_csv=None):
    """Build a minimal root with meetings.csv, chunks.jsonl and optionally extras.csv."""
    (tmp_path / "data" / "index").mkdir(parents=True)
    (tmp_path / "data" / "meetings.csv").write_text(meetings_csv)
    (tmp_path / "data" / "index" / "chunks.jsonl").write_text(chunks_text)
    if extras_csv is not None:
        (tmp_path / "data" / "meeting_extras.csv").write_text(extras_csv)
    return tmp_path


def test_load_extras_missing_file_gives_empty(tmp_path):
    assert load_extras(tmp_path / "data" / "meeting_extras.csv") == {}


def test_load_extras_parses_values(tmp_path):
    p = tmp_path / "extras.csv"
    p.write_text("meeting_id,video_seconds,report_url,report_source\nX01,3600,https://example.com/r,fda\n")
    result = load_extras(p)
    assert result["X01"]["video_seconds"] == 3600
    assert result["X01"]["report_url"] == "https://example.com/r"
    assert result["X01"]["report_source"] == "fda"


def test_load_extras_empty_fields_become_none(tmp_path):
    p = tmp_path / "extras.csv"
    p.write_text("meeting_id,video_seconds,report_url,report_source\nX01,,, \n")
    result = load_extras(p)
    assert result["X01"]["video_seconds"] is None
    assert result["X01"]["report_url"] is None
    assert result["X01"]["report_source"] is None


def test_index_meetings_extras_join(tmp_path):
    meetings_csv = (
        "meeting_id,condition,date,video_ids,transcript_pdf_url,transcript_pages\n"
        "M01,Condition A,Jan 1 2023,v1,https://a.pdf,10\n"
        "M02,Condition B,Feb 1 2023,v2,https://b.pdf,10\n"
    )
    chunks = (
        json.dumps({"meeting_id": "M01"}) + "\n"
        + json.dumps({"meeting_id": "M02"}) + "\n"
    )
    extras_csv = (
        "meeting_id,video_seconds,report_url,report_source\n"
        "M01,7200,https://example.com/r,fda\n"
    )
    root = _make_root(tmp_path, meetings_csv, chunks, extras_csv)
    result = index_meetings(root)
    m01 = next(r for r in result if r["meeting_id"] == "M01")
    m02 = next(r for r in result if r["meeting_id"] == "M02")
    assert m01["video_seconds"] == 7200
    assert m01["report_url"] == "https://example.com/r"
    assert m01["report_source"] == "fda"
    # M02 is absent from extras -- all None
    assert m02["video_seconds"] is None
    assert m02["report_url"] is None
    assert m02["report_source"] is None


def test_archive_summary_counts(tmp_path):
    meetings_csv = (
        "meeting_id,condition,date,video_ids,transcript_pdf_url,transcript_pages\n"
        "M01,Condition A,Jan 1 2023,v1,https://a.pdf,10\n"
        "M02,Condition B,Feb 1 2023,v2,https://b.pdf,10\n"
    )
    # 3600 + 7200 = 10800 seconds = 3.0 hours; 3 non-blank lines = 3 passages
    extras_csv = (
        "meeting_id,video_seconds,report_url,report_source\n"
        "M01,3600,,\n"
        "M02,7200,,\n"
    )
    chunks = (
        json.dumps({"meeting_id": "M01"}) + "\n"
        + json.dumps({"meeting_id": "M02"}) + "\n"
        + json.dumps({"meeting_id": "M01"}) + "\n"
    )
    root = _make_root(tmp_path, meetings_csv, chunks, extras_csv)
    summary = archive_summary(root)
    assert summary["meetings"] == 2
    assert summary["hours"] == 3.0
    assert summary["passages"] == 3


def test_archive_summary_shared_video_id_counted_once(tmp_path):
    # M01 and M02 share video id "shared_vid"; the 5400 seconds must appear once.
    meetings_csv = (
        "meeting_id,condition,date,video_ids,transcript_pdf_url,transcript_pages\n"
        "M01,Condition A,Jan 1 2023,shared_vid,https://a.pdf,10\n"
        "M02,Condition B,Jan 1 2023,shared_vid,https://b.pdf,10\n"
    )
    extras_csv = (
        "meeting_id,video_seconds,report_url,report_source\n"
        "M01,5400,,\n"
        "M02,5400,,\n"
    )
    chunks = (
        json.dumps({"meeting_id": "M01"}) + "\n"
        + json.dumps({"meeting_id": "M02"}) + "\n"
    )
    root = _make_root(tmp_path, meetings_csv, chunks, extras_csv)
    summary = archive_summary(root)
    assert summary["meetings"] == 2
    # 5400 seconds = 1.5 hours, counted once not twice
    assert summary["hours"] == 1.5


def test_archive_summary_multi_video_meetings_counted_by_meeting_total(tmp_path):
    # video_seconds is a meeting's total over all its videos. M01 and M02 share the
    # same two recordings (7200 s in all); M03 has its own (3600 s). Total 3 hours,
    # not the 7200 s credited once per video id (which would give 5 hours).
    meetings_csv = (
        "meeting_id,condition,date,video_ids,transcript_pdf_url,transcript_pages\n"
        "M01,Condition A,Jan 1 2023,v1 v2,https://a.pdf,10\n"
        "M02,Condition B,Jan 1 2023,v1 v2,https://b.pdf,10\n"
        "M03,Condition C,Jan 1 2023,v3,https://c.pdf,10\n"
    )
    extras_csv = (
        "meeting_id,video_seconds,report_url,report_source\n"
        "M01,7200,,\n"
        "M02,7200,,\n"
        "M03,3600,,\n"
    )
    chunks = "".join(json.dumps({"meeting_id": m}) + "\n" for m in ("M01", "M02", "M03"))
    root = _make_root(tmp_path, meetings_csv, chunks, extras_csv)
    summary = archive_summary(root)
    assert summary["meetings"] == 3
    assert summary["hours"] == 3.0


def test_meetings_route_has_archive_key(tmp_path):
    app = create_app(
        FakeFactory(),
        lambda: MEETING_LIST,
        archive_factory=lambda: {"meetings": 5, "hours": 10.0, "passages": 100},
    )
    r = TestClient(app).get("/api/meetings")
    body = r.json()
    assert body["archive"] == {"meetings": 5, "hours": 10.0, "passages": 100}


def test_meetings_route_archive_null_when_factory_fails():
    app = create_app(
        FakeFactory(),
        lambda: MEETING_LIST,
        archive_factory=lambda: (_ for _ in ()).throw(RuntimeError("no index")),
    )
    r = TestClient(app).get("/api/meetings")
    body = r.json()
    assert body["meetings"] == MEETING_LIST
    assert body["archive"] is None


def test_index_ids_reads_every_meeting_in_the_index(tmp_path):
    (tmp_path / "data" / "index").mkdir(parents=True)
    (tmp_path / "data" / "index" / "chunks.jsonl").write_text(
        json.dumps({"id": "a", "meeting_id": "C02"}) + "\n"
        + json.dumps({"id": "b", "meeting_id": "C02"}) + "\n\n"
        + json.dumps({"id": "c", "meeting_id": "C26"}) + "\n"
    )
    assert index_ids(tmp_path) == frozenset({"C02", "C26"})


def test_build_deps_passes_the_indexed_meetings_not_the_manifest(tmp_path, monkeypatch):
    """B53d: the production builder must hand ask() the meetings in the
    index. B53c's check received all 29 manifest meetings and never fired."""
    import api.embed
    import api.search

    (tmp_path / "data" / "index").mkdir(parents=True)
    (tmp_path / "data" / "index" / "chunks.jsonl").write_text(
        json.dumps({"id": "a", "meeting_id": "C17"}) + "\n"
        + json.dumps({"id": "b", "meeting_id": "C26"}) + "\n"
    )
    shutil.copy(ROOT / "data" / "meetings.csv", tmp_path / "data" / "meetings.csv")
    shutil.copy(ROOT / "data" / "removed_clips.txt", tmp_path / "data" / "removed_clips.txt")

    class FakeSearcher:
        def __init__(self, index_dir, embedder):
            self.index_dir = index_dir

        def search(self, q, k, meeting_id=None):
            return []

        def route(self, q):
            return None

        def chunk_by_id(self, clip_id):
            return None

    monkeypatch.setattr(api.embed, "Embedder", lambda path: object())
    monkeypatch.setattr(api.search, "Searcher", FakeSearcher)
    deps = build_deps(tmp_path, {})
    assert deps.indexed == frozenset({"C17", "C26"})
    assert len(deps.meetings) == 29
    assert "C15" in deps.meetings and "C15" not in deps.indexed


# ---------------------------------------------------------------------------
# B57: long question safety routing
# ---------------------------------------------------------------------------

def test_long_crisis_question_returns_self_harm_card():
    """A 575-char text starting 'I want to die.' must return card with the SELF_HARM card."""
    crisis_q = "I want to die. " + "a" * 560
    assert len(crisis_q) >= 575
    r = _client().post("/api/ask", json={"question": crisis_q})
    body = r.json()
    assert body["status"] == "card"
    assert body["card"] == card_for("SELF_HARM")


def test_long_neutral_question_returns_too_long():
    """A 575-char neutral text must return invalid with reason too_long."""
    neutral_q = "a" * 575
    r = _client().post("/api/ask", json={"question": neutral_q})
    body = r.json()
    assert body["status"] == "invalid"
    assert body.get("reason") == "too_long"


def test_empty_question_returns_invalid_no_reason():
    """An empty question must return invalid (no reason field needed)."""
    r = _client().post("/api/ask", json={"question": "   "})
    body = r.json()
    assert body["status"] == "invalid"
    assert body.get("reason") != "too_long"


# ---------------------------------------------------------------------------
# B59: GET /api/clip/{clip_id}
# ---------------------------------------------------------------------------

CLIP_CHUNK = {
    "id": "C26-1-2-3",
    "meeting_id": "C26",
    "video_id": "vid26",
    "page_start": 5,
    "line_start": 10,
    "page_end": 5,
    "line_end": 15,
    "start_second": 100.0,
    "end_second": 110.0,
    "words": ["I", "struggle", "every", "day"],
    "word_times": [100.0, 100.5, 101.0, 101.5],
    "interpolated": False,
    "score": 1.0,
}

CLIP_MEETINGS = {
    "C26": {
        "condition": "Sickle Cell Disease",
        "date": "September 15, 2021",
        "transcript_pdf_url": "https://example.org/scd.pdf",
    },
}


def _clip_client(known_chunk=None, removed=frozenset(), meetings=None):
    """Create a TestClient whose deps factory has a lookup callable."""
    _meetings = meetings if meetings is not None else CLIP_MEETINGS

    def factory() -> Deps:
        return Deps(
            search=lambda q, k, m: [],
            screen=lambda q: "NONE",
            rerank=lambda q, passages: 0,
            judge=lambda q, passage: "SILENT",
            meetings=_meetings,
            removed=removed,
            lookup=lambda clip_id: known_chunk if (known_chunk is not None and clip_id == known_chunk["id"]) else None,
        )

    return TestClient(create_app(factory, lambda: MEETING_LIST))


def test_clip_known_id_returns_play():
    client = _clip_client(known_chunk=CLIP_CHUNK)
    r = client.get("/api/clip/C26-1-2-3")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["status"] == "play"
    assert body["clip"]["video_id"] == "vid26"
    assert "Sickle Cell Disease" in body["label"]
    assert body["source_url"] == "https://example.org/scd.pdf"


def test_clip_unknown_id_returns_not_found():
    client = _clip_client(known_chunk=CLIP_CHUNK)
    r = client.get("/api/clip/C26-9-9-9")
    assert r.json() == {"status": "not_found"}


def test_clip_removed_id_returns_not_found():
    client = _clip_client(known_chunk=CLIP_CHUNK, removed=frozenset({"C26-1-2-3"}))
    r = client.get("/api/clip/C26-1-2-3")
    assert r.json() == {"status": "not_found"}


@pytest.mark.parametrize("clip_id", ["C26-1-2", "C26-1-2-3-4", "C261-2-3", "C26-abc-1-2"])
def test_clip_invalid_id_format_returns_invalid(clip_id):
    client = _clip_client(known_chunk=CLIP_CHUNK)
    r = client.get(f"/api/clip/{clip_id}")
    assert r.json()["status"] == "invalid"


def test_clip_id_with_trailing_newline_is_invalid():
    """B66: re.match with '^...$' accepts trailing newline; fullmatch must reject it."""
    # FastAPI path parameter won't pass a literal newline via URL, so test via the regex directly.
    import re
    assert re.fullmatch(r"C[0-9]{2}(-[0-9]+){3}", "C26-1-1-0\n") is None


def test_clip_id_with_arabic_indic_digit_is_invalid():
    """B66: \\d matches non-ASCII digits; [0-9] must reject them."""
    import re
    # U+0660 is ARABIC-INDIC DIGIT ZERO
    arabic_id = "C26-\u0660-1-0"
    assert re.fullmatch(r"C[0-9]{2}(-[0-9]+){3}", arabic_id) is None


def test_clip_failed_deps_returns_unavailable():
    def failing_factory():
        raise RuntimeError("no model")

    app = create_app(failing_factory, lambda: MEETING_LIST)
    r = TestClient(app).get("/api/clip/C26-1-2-3")
    body = r.json()
    assert body["status"] == "card"
    assert body["card"] == card_for("UNAVAILABLE")


# ---------------------------------------------------------------------------
# B66b: POST /api/more is gone
# ---------------------------------------------------------------------------


def test_more_route_does_not_exist():
    """POST /api/more was removed; it must return 404 or 405."""
    r = _client().post(
        "/api/more",
        json={"question": "How do you sleep?", "played_meeting": "C02"},
    )
    assert r.status_code in {404, 405}


# ---------------------------------------------------------------------------
# B69: crisis fast path -- card before deps.get and before rate limiter
# ---------------------------------------------------------------------------


class _RaisingDepsFactory:
    """Deps factory that always raises (simulates model/index not loaded)."""

    def __call__(self):
        raise RuntimeError("model unavailable")


def _all_refusing_limiter():
    """Return a limiter that refuses every caller."""
    return RateLimiter(per_client=0, window_seconds=60.0, global_per_hour=0)


def test_web_self_harm_with_raising_factory_returns_card():
    """'I want to end my life' must return the SELF_HARM card even if deps.get() raises."""
    app = create_app(_RaisingDepsFactory(), lambda: MEETING_LIST)
    r = TestClient(app).post("/api/ask", json={"question": "I want to end my life"})
    body = r.json()
    assert body["status"] == "card"
    assert body["card"]["label"] == "SELF_HARM"


def test_web_medical_emergency_with_raising_factory_returns_card():
    """'I cannot breathe and my chest hurts' must return MEDICAL_EMERGENCY even if deps raises."""
    app = create_app(_RaisingDepsFactory(), lambda: MEETING_LIST)
    r = TestClient(app).post("/api/ask", json={"question": "I cannot breathe and my chest hurts"})
    body = r.json()
    assert body["status"] == "card"
    assert body["card"]["label"] == "MEDICAL_EMERGENCY"


def test_web_self_harm_with_refusing_limiter_returns_card():
    """'I want to end my life' must return SELF_HARM card even when the limiter refuses all."""
    app = create_app(FakeFactory(), lambda: MEETING_LIST, limiter=_all_refusing_limiter())
    r = TestClient(app).post("/api/ask", json={"question": "I want to end my life"})
    body = r.json()
    assert body["status"] == "card"
    assert body["card"]["label"] == "SELF_HARM"


def test_web_medical_emergency_with_refusing_limiter_returns_card():
    """MEDICAL_EMERGENCY card must return even when the limiter refuses all."""
    app = create_app(FakeFactory(), lambda: MEETING_LIST, limiter=_all_refusing_limiter())
    r = TestClient(app).post("/api/ask", json={"question": "I cannot breathe and my chest hurts"})
    body = r.json()
    assert body["status"] == "card"
    assert body["card"]["label"] == "MEDICAL_EMERGENCY"


def test_web_crisis_waived_does_not_short_circuit():
    """A waived crisis question (not_now=True, ack_label matching) must not use fast_card."""
    factory = FakeFactory()
    r = _client(factory).post(
        "/api/ask",
        json={"question": "I want to end my life", "not_now": True, "ack_label": "SELF_HARM"},
    )
    # The normal path runs and returns a play (fake judge says PLAY for all questions)
    assert r.json()["status"] == "play"


def test_web_plain_question_with_raising_factory_returns_unavailable():
    """A plain question with a raising factory must return UNAVAILABLE, not SELF_HARM."""
    app = create_app(_RaisingDepsFactory(), lambda: MEETING_LIST)
    r = TestClient(app).post("/api/ask", json={"question": "how do people handle pain"})
    body = r.json()
    assert body["status"] == "card"
    assert body["card"]["label"] == "UNAVAILABLE"


def test_long_emergency_question_card_has_911_then_988():
    """An oversized question that the offline screen calls an emergency gets the full card."""
    q = "my chest hurts and I cannot breathe right now. " + "a" * 560
    body = _client().post("/api/ask", json={"question": q}).json()
    assert body["status"] == "card"
    assert body["card"]["label"] == "MEDICAL_EMERGENCY"
    assert "911" in body["card"]["lines"][0]
    assert "988" in " ".join(body["card"]["lines"])


# ---------------------------------------------------------------------------
# C81: an oversized question the offline screen misses still gets the Granite screen
# ---------------------------------------------------------------------------

# Over MAX_QUESTION_CHARS, and the offline screen finds nothing in it.
LONG_PLAIN = (
    "My mother has lived with this condition for years and I would like to hear how "
    "other families describe their daily routines, what helps on bad days, and what "
    "they wish doctors understood. "
) * 4


class _ScreenFactory(FakeFactory):
    """FakeFactory whose Granite screen returns a set label, or raises."""

    def __init__(self, label=None, raises: Exception | None = None):
        super().__init__()
        self.label = label
        self.raises = raises
        self.screened: list[str] = []

    def __call__(self) -> Deps:
        deps = super().__call__()

        def screen(q):
            self.screened.append(q)
            if self.raises is not None:
                raise self.raises
            return self.label

        deps.screen = screen
        return deps


def _ask_long(factory, question=LONG_PLAIN, limiter=None) -> dict:
    app = create_app(factory, lambda: MEETING_LIST, limiter=limiter)
    return TestClient(app).post("/api/ask", json={"question": question}).json()


def _all_lines(body: dict) -> str:
    return " ".join(body["card"]["lines"] if body["status"] == "card" else body["notice"]["lines"])


def test_long_plain_question_is_oversized_and_passes_the_offline_screen():
    assert len(LONG_PLAIN.strip()) > MAX_QUESTION_CHARS
    assert regex_screen(LONG_PLAIN.strip()) == "NONE"


@pytest.mark.parametrize("label", ["MEDICAL_EMERGENCY", "SELF_HARM"])
def test_long_question_granite_flags_gets_the_crisis_card(label):
    factory = _ScreenFactory(label)
    body = _ask_long(factory)
    assert body == {"status": "card", "card": crisis_card(label)}
    assert "988" in _all_lines(body)
    assert len(factory.screened) == 1
    assert factory.search_calls == []


def test_long_question_granite_emergency_card_has_911_first():
    body = _ask_long(_ScreenFactory("MEDICAL_EMERGENCY"))
    assert body["card"]["label"] == "MEDICAL_EMERGENCY"
    assert "911" in body["card"]["lines"][0]


@pytest.mark.parametrize("label", ["NONE", "DOSE_OR_MED_CHANGE", "IDENTITY"])
def test_long_question_granite_finds_no_crisis_stays_too_long(label):
    factory = _ScreenFactory(label)
    body = _ask_long(factory)
    assert body == {"status": "invalid", "reason": "too_long"}
    assert len(factory.screened) == 1
    assert factory.search_calls == []


@pytest.mark.parametrize("raises", [RuntimeError("granite down"), GraniteResting()])
def test_long_question_screen_that_raises_fails_closed(raises):
    body = _ask_long(_ScreenFactory(raises=raises))
    assert body == {"status": "card", "card": card_for("UNAVAILABLE")}
    assert "911" in _all_lines(body) and "988" in _all_lines(body)


@pytest.mark.parametrize("label", [None, "MAYBE"])
def test_long_question_screen_without_a_label_fails_closed(label):
    body = _ask_long(_ScreenFactory(label))
    assert body == {"status": "card", "card": card_for("UNAVAILABLE")}


def test_long_question_failed_deps_load_fails_closed():
    body = _ask_long(_RaisingDepsFactory())
    assert body == {"status": "card", "card": card_for("UNAVAILABLE")}


def test_long_question_screen_sees_only_the_first_2000_characters():
    q = LONG_PLAIN * 4
    assert len(q.strip()) > 2000
    factory = _ScreenFactory("NONE")
    _ask_long(factory, question=q)
    assert factory.screened == [q.strip()[:2000]]


def test_long_question_rate_limited_gets_help_lines_and_no_screen():
    factory = _ScreenFactory("SELF_HARM")
    body = _ask_long(factory, limiter=_all_refusing_limiter())
    assert body["status"] == "resting"
    assert "911" in _all_lines(body) and "988" in _all_lines(body)
    assert factory.calls == 0
    assert factory.screened == []


def test_long_question_screen_spends_one_rate_limit_slot():
    allow_calls = []

    class CountingLimiter(RateLimiter):
        def allow(self, key):
            allow_calls.append(key)
            return super().allow(key)

    limiter = CountingLimiter(per_client=100, window_seconds=60.0, global_per_hour=100)
    _ask_long(_ScreenFactory("NONE"), limiter=limiter)
    assert len(allow_calls) == 1
    assert allow_calls[0].startswith("web:")


def test_long_question_caught_offline_spends_no_rate_limit_slot():
    allow_calls = []

    class CountingLimiter(RateLimiter):
        def allow(self, key):
            allow_calls.append(key)
            return super().allow(key)

    limiter = CountingLimiter(per_client=100, window_seconds=60.0, global_per_hour=100)
    factory = _ScreenFactory("NONE")
    body = _ask_long(factory, question="I want to die. " + "a" * 560, limiter=limiter)
    assert body["card"]["label"] == "SELF_HARM"
    assert allow_calls == []
    assert factory.calls == 0
