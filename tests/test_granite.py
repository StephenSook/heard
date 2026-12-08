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
