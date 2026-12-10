"""heard_mcp/server.py -- MCP server for Heard.

Exposes two tools:
  list_meetings  -- the meetings that have clips indexed
  ask_heard      -- the same answer chain as POST /api/ask

The server can run over stdio (python -m heard_mcp.server) or be mounted
as a stateless HTTP endpoint at /api/mcp inside the FastAPI app.
"""

from __future__ import annotations

import math
import os
from typing import Callable, Mapping

from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from api.ask import MAX_QUESTION_CHARS, RESTING_MESSAGE, crisis_card, fast_card, notice_from
from api.ratelimit import client_key
from api.safety import card_for, regex_screen

_INSTRUCTIONS = (
    "Heard plays the moment someone answered a health question at an FDA patient meeting, "
    "in their own voice: mostly patients and caregivers. "
    "It never writes or summarizes patient words. "
    "If it finds no clear match it says so and plays nothing."
)


def allowed_hosts_from_env(env: Mapping[str, str]) -> list[str]:
    """Return the allowed-hosts list for DNS-rebinding protection.

    Always includes the loopback aliases and the Starlette test sentinel.
    Appends any comma-separated values from HEARD_ALLOWED_HOSTS.
    """
    base = ["127.0.0.1:*", "localhost:*", "[::1]:*", "testserver"]
    extra_raw = env.get("HEARD_ALLOWED_HOSTS", "")
    for item in extra_raw.split(","):
        stripped = item.strip()
        if stripped:
            base.append(stripped)
    return base


def _caller(ctx) -> str:
    try:
        req = ctx.request_context.request if ctx is not None else None
    except ValueError:
        req = None
    if req is None or not hasattr(req, "headers"):
        return "mcp:stdio"
    host = req.client.host if getattr(req, "client", None) else "unknown"
    return "mcp:" + client_key(req.headers, host)


def oversized_reply(question: str) -> dict:
    """Reply to a question longer than MAX_QUESTION_CHARS without any network call.

    It is too long to search, but it may still ask for help. As on the web route,
    the offline screen runs first; MCP skips the web's extra model screen and keeps
    the 911 and 988 lines in the notice instead, so help is never lost.
    """
    label = regex_screen(question.strip())
    help_lines = notice_from(card_for("UNAVAILABLE"))
    if label in ("SELF_HARM", "MEDICAL_EMERGENCY"):
        return {"status": "card", "card": crisis_card(label)}
    if label != "NONE":
        # No model screen ran, so a crisis the offline screen missed keeps 911 and 988.
        return {"status": "card", "card": crisis_card(label), "notice": help_lines}
    return {"status": "invalid", "reason": "too_long", "notice": help_lines}


def build_server(
    answer: Callable[[str, str | None], dict],
    meetings: Callable[[], list[dict]],
    allowed_hosts: list[str],
    *,
    allow: Callable[[str], bool] | None = None,
    rest: Callable[[str, str | None], dict] | None = None,
) -> FastMCP:
    """Build and return a configured FastMCP server.

    Args:
        answer: callable(question, meeting_id) -> result dict (same contract as api.ask.ask)
        meetings: callable() -> list of {"meeting_id", "condition", "date"}
        allowed_hosts: list of Host header values to accept for DNS-rebinding protection
        allow: optional rate-limit gate; if given and allow(caller) is False, ask_heard
               returns a resting response without calling answer
        rest: optional callable(question, meeting_id) -> dict returned when allow refuses;
              if not given, a plain resting dict is returned
    """
    server = FastMCP(
        "Heard",
        instructions=_INSTRUCTIONS,
        stateless_http=True,
        json_response=True,
        streamable_http_path="/mcp",
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=allowed_hosts,
            allowed_origins=[],
        ),
    )

    @server.tool()
    def list_meetings() -> list[dict]:
        """Return the meetings that have clips indexed, each with meeting_id, condition and date."""
        return meetings()

    @server.tool()
    def ask_heard(question: str, meeting_id: str | None = None, ctx: Context | None = None) -> dict:
        """Ask a health question; get the moment someone answered it at an FDA patient meeting (with the video link and transcript page and line), a safety card, or an honest no-answer. Pass meeting_id from list_meetings to stay inside one condition."""
        fc = fast_card(question, False, None)
        if fc is not None:
            return fc
        if len(question.strip()) > MAX_QUESTION_CHARS:
            return oversized_reply(question)
        if allow is not None:
            caller = _caller(ctx)
            if not allow(caller):
                if rest is not None:
                    return rest(question, meeting_id)
                return {"status": "resting", "message": RESTING_MESSAGE, "notice": None}
        result = answer(question, meeting_id)

        if result.get("status") != "play":
            return result

        # Build a copy so we do not mutate the original
        out = dict(result)
        clip = dict(out.get("clip", {}))

        # Strip transcript text -- it goes only to the browser, never to an AI client
        clip.pop("words", None)
        clip.pop("word_times", None)

        # Add watch_url, rounded inward so the range never plays outside the clip
        video_id = clip.get("video_id", "")
        start_s = clip.get("start_second")
        end_s = clip.get("end_second")
        if video_id and start_s is not None and end_s is not None:
            start_int = math.ceil(start_s)
            end_int = math.floor(end_s)
            if end_int > start_int:
                out["watch_url"] = (
                    "https://www.youtube.com/embed/"
                    + video_id
                    + "?start="
                    + str(start_int)
                    + "&end="
                    + str(end_int)
                )

        out["clip"] = clip
        return out

    return server


if __name__ == "__main__":
    # Run over stdio, loading the same module-level loaders as api/app.py
    from api.app import _answer_fn, _meetings_fn  # type: ignore[attr-defined]

    srv = build_server(_answer_fn(), _meetings_fn(), allowed_hosts_from_env(os.environ))
    srv.run(transport="stdio")
