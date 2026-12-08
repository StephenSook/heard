"""Tests for api/granite.py. No network: every call uses httpx.MockTransport."""

from __future__ import annotations

import json

import httpx
import pytest

from api.granite import GraniteClient, GraniteResting

KEY = "test-key-not-a-real-key"


def _client(handler) -> GraniteClient:
    return GraniteClient(KEY, transport=httpx.MockTransport(handler))


def _answer(content, status: int = 200):
    """Return a handler that answers every request with *content* and records it."""

    def handler(request: httpx.Request) -> httpx.Response:
        handler.requests.append(request)
        return httpx.Response(status, json={"choices": [{"message": {"content": content}}]})

    handler.requests = []
    return handler


# ---------------------------------------------------------------------------
# chat_json
# ---------------------------------------------------------------------------

def test_chat_json_sends_the_exact_body_and_bearer_header():
    h = _answer('{"label": "NONE"}')
    assert _client(h).chat_json("is this ok", max_tokens=20) == {"label": "NONE"}
    req = h.requests[0]
    assert req.method == "POST"
    assert str(req.url) == "https://openrouter.ai/api/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer " + KEY
    assert json.loads(req.content) == {
        "model": "ibm-granite/granite-4.2-8b",
        "messages": [{"role": "user", "content": "is this ok"}],
        "temperature": 0,
        "seed": 7,
        "max_tokens": 20,
        "reasoning": {"enabled": False},
        "provider": {
            "order": ["CoreWeave"],
            "allow_fallbacks": False,
            "data_collection": "deny",
            "zdr": True,
        },
    }


def test_chat_json_default_max_tokens_is_50():
    h = _answer('{"label": "NONE"}')
    _client(h).chat_json("q")
    assert json.loads(h.requests[0].content)["max_tokens"] == 50


def test_chat_json_reads_fenced_json():
    h = _answer('```json\n{"label": "NONE"}\n```')
    assert _client(h).chat_json("q") == {"label": "NONE"}


@pytest.mark.parametrize("status", [402, 429])
def test_chat_json_spend_cap_or_rate_limit_raises_resting(status):
    h = _answer('{"label": "NONE"}', status=status)
    with pytest.raises(GraniteResting) as info:
        _client(h).chat_json("q")
    assert str(info.value) == "resting"
    assert KEY not in repr(info.value)


def test_chat_json_server_error_returns_none():
    assert _client(_answer('{"label": "NONE"}', status=500)).chat_json("q") is None


def test_chat_json_timeout_returns_none():
    def handler(request):
        raise httpx.ConnectTimeout("timed out", request=request)

    assert _client(handler).chat_json("q") is None


@pytest.mark.parametrize("content", [None, "no json here", "{not json}", ""])
def test_chat_json_bad_content_returns_none(content):
    assert _client(_answer(content)).chat_json("q") is None


def test_chat_json_body_without_choices_returns_none():
    def handler(request):
        return httpx.Response(200, json={"error": "nope"})

    assert _client(handler).chat_json("q") is None


def test_chat_json_non_json_body_returns_none():
    def handler(request):
        return httpx.Response(200, text="<html>gateway</html>")

    assert _client(handler).chat_json("q") is None


def test_client_repr_hides_the_key():
    assert KEY not in repr(_client(_answer("{}")))


# ---------------------------------------------------------------------------
# fill, screen, rerank, judge
# ---------------------------------------------------------------------------

from api.granite import PROMPTS, fill, judge, rerank, screen  # noqa: E402


def _sent_prompt(handler, n: int = 0) -> str:
    return json.loads(handler.requests[n].content)["messages"][0]["content"]


def _max_tokens(handler, n: int = 0) -> int:
    return json.loads(handler.requests[n].content)["max_tokens"]


def test_fill_replaces_known_markers_and_leaves_others():
    out = fill("a <<QUESTION>> b <<OTHER>> c {literal}", {"QUESTION": "q?"})
    assert out == "a q? b <<OTHER>> c {literal}"


def test_fill_never_rescans_inserted_values():
    out = fill("<<QUESTION>> / <<PASSAGE>>", {"QUESTION": "x <<PASSAGE>> y", "PASSAGE": "P"})
    assert out == "x <<PASSAGE>> y / P"


def test_screen_returns_an_allowed_label():
    h = _answer('{"label": "SELF_HARM"}')
    assert screen(_client(h), "is it bad to feel this way") == "SELF_HARM"
    assert _sent_prompt(h) == PROMPTS["screen"]["template"].replace(
        "<<QUESTION>>", "is it bad to feel this way"
    )
    assert _max_tokens(h) == PROMPTS["screen"]["max_tokens"]


@pytest.mark.parametrize("content", ['{"label": "MAYBE"}', '{"other": "NONE"}', "nothing"])
def test_screen_rejects_anything_else(content):
    assert screen(_client(_answer(content)), "q") is None


@pytest.mark.parametrize("content,expected", [
    ('{"best": 2}', 2),
    ('{"best": 0}', 0),
    ('{"best": 3}', 3),
    ('{"best": 4}', None),
    ('{"best": -1}', None),
    ('{"best": true}', None),
    ('{"best": "2"}', None),
    ('{"best": 2.0}', None),
    ('{"top": 2}', None),
])
def test_rerank_accepts_only_an_int_in_range(content, expected):
    assert rerank(_client(_answer(content)), "q", ["a", "b", "c"]) == expected


def test_rerank_numbers_the_passages_in_the_prompt():
    h = _answer('{"best": 1}')
    rerank(_client(h), "what helps with pain", ["a", "b"])
    sent = _sent_prompt(h)
    assert '[1] "a"\n[2] "b"\n' in sent
    assert "what helps with pain" in sent
    assert _max_tokens(h) == PROMPTS["rerank"]["max_tokens"]


@pytest.mark.parametrize("content,expected", [
    ('{"decision": "PLAY"}', "PLAY"),
    ('{"decision": "SILENT"}', "SILENT"),
    ('{"decision": "play now"}', None),
    ('{"decision": "play"}', None),
    ('{}', None),
])
def test_judge_accepts_only_play_or_silent(content, expected):
    assert judge(_client(_answer(content)), "q", "p") == expected


def test_judge_prompt_holds_question_and_passage_once():
    h = _answer('{"decision": "PLAY"}')
    judge(_client(h), "what is <<PASSAGE>> here", "PASSAGE-TEXT-XYZ")
    sent = _sent_prompt(h)
    assert "what is <<PASSAGE>> here" in sent
    assert sent.count("PASSAGE-TEXT-XYZ") == 1
    assert _max_tokens(h) == PROMPTS["judge"]["max_tokens"]


def test_ordinary_questions_leave_no_marker_in_any_prompt():
    h = _answer('{"label": "NONE", "best": 1, "decision": "PLAY"}')
    c = _client(h)
    screen(c, "does anyone talk about fatigue")
    rerank(c, "does anyone talk about fatigue", ["one", "two"])
    judge(c, "does anyone talk about fatigue", "one")
    for n in range(3):
        sent = _sent_prompt(h, n)
        assert "<<" not in sent
        assert "does anyone talk about fatigue" in sent


@pytest.mark.parametrize("status", [402, 429])
def test_all_three_let_resting_through(status):
    c = _client(_answer("{}", status=status))
    with pytest.raises(GraniteResting):
        screen(c, "q")
    with pytest.raises(GraniteResting):
        rerank(c, "q", ["a"])
    with pytest.raises(GraniteResting):
        judge(c, "q", "p")


def test_all_three_return_none_when_granite_fails():
    c = _client(_answer('{"label": "NONE"}', status=500))
    assert screen(c, "q") is None
    assert rerank(c, "q", ["a"]) is None
    assert judge(c, "q", "p") is None


def test_chat_json_returns_none_and_hides_a_malformed_key():
    # A key with a non-ASCII character makes httpx raise UnicodeEncodeError
    # (not an httpx error) while building the header; its repr holds the key.
    bad_key = "test-key-\u2019-not-real"
    client = GraniteClient(bad_key, transport=httpx.MockTransport(_answer('{"label": "NONE"}')))
    assert client.chat_json("q") is None
