"""api/app.py -- the web API: GET /api/health, GET /api/meetings, GET /api/evidence,
GET /api/clip/{clip_id}, POST /api/ask, and the MCP endpoint at /api/mcp.

The search index, the embedding model and the Granite client load lazily on the
first request that needs them, so /api/health answers without loading anything.
Environment values (the OpenRouter key) are read, never printed or logged.
"""

from __future__ import annotations

import csv
import json
import os
import re
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable, Mapping

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from api import granite
from api.ask import MAX_QUESTION_CHARS, RESTING_MESSAGE, Deps, ask, crisis_card, fast_card, input_ok, load_removed, notice_from, resting_reply, shared_clip
from api.evidence import load_evidence
from api.ratelimit import RateLimiter, client_key
from api.safety import card_for, combine, regex_screen

ROOT = Path(__file__).resolve().parent.parent

_NO_STORE = {"Cache-Control": "no-store"}

# How much of an oversized question the Granite safety check reads.
OVERSIZED_SCREEN_CHARS = 2000


def load_meetings(path: Path) -> dict[str, dict]:
    """Return meeting_id -> {"condition", "date", "transcript_pdf_url"} from the manifest."""
    with open(path, newline="") as f:
        return {
            row["meeting_id"]: {
                "condition": row["condition"],
                "date": row["date"],
                "transcript_pdf_url": row["transcript_pdf_url"],
            }
            for row in csv.DictReader(f)
        }


def load_extras(path: Path) -> dict[str, dict]:
    """Return meeting_id -> {video_seconds, report_url, report_source} from meeting_extras.csv.

    A missing file returns {}. Empty fields become None. video_seconds is an int.
    """
    if not path.exists():
        return {}
    with open(path, newline="") as f:
        out: dict[str, dict] = {}
        for row in csv.DictReader(f):
            vs = row.get("video_seconds", "").strip()
            ru = row.get("report_url", "").strip() or None
            rs = row.get("report_source", "").strip() or None
            out[row["meeting_id"]] = {
                "video_seconds": int(vs) if vs else None,
                "report_url": ru,
                "report_source": rs,
            }
        return out


def granite_fns(api_key: str | None, transport=None) -> tuple[Callable, Callable, Callable]:
    """Return (screen, rerank, judge) callables.

    With no key, all three return None without any network call, so the
    decision chain fails closed to the UNAVAILABLE card.
    """
    if not api_key:
        return (lambda q: None), (lambda q, passages: None), (lambda q, passage: None)
    client = granite.GraniteClient(api_key, transport=transport)
    return (
        lambda q: granite.screen(client, q),
        lambda q, passages: granite.rerank(client, q, passages),
        lambda q, passage: granite.judge(client, q, passage),
    )


def index_ids(root: Path) -> frozenset[str]:
    """Return the meeting_id of every line in data/index/chunks.jsonl."""
    ids: set[str] = set()
    with open(root / "data/index/chunks.jsonl") as f:
        for line in f:
            line = line.strip()
            if line:
                ids.add(json.loads(line)["meeting_id"])
    return frozenset(ids)


def build_deps(root: Path, env: Mapping[str, str]) -> Deps:
    """Load the index, the embedding model and the Granite client."""
    from api.embed import Embedder
    from api.search import Searcher

    searcher = Searcher(
        root / "data/index", Embedder(root / "models/granite-embedding-english-r2-int8")
    )
    screen, rerank, judge = granite_fns(env.get("OPENROUTER_API_KEY"))
    return Deps(
        search=lambda q, k, m: searcher.search(q, k, meeting_id=m),
        screen=screen,
        rerank=rerank,
        judge=judge,
        meetings=load_meetings(root / "data/meetings.csv"),
        route=lambda q: searcher.route(q),
        nearby=lambda q: searcher.rank(q),
        removed=load_removed(root / "data/removed_clips.txt"),
        indexed=index_ids(root),
        lookup=searcher.chunk_by_id,
    )


def index_meetings(root: Path) -> list[dict]:
    """Return the meetings that have chunks in the index, sorted by condition.

    Each entry includes video_seconds, report_url and report_source from
    meeting_extras.csv (None when absent). Raises when the index file is missing.
    """
    ids = index_ids(root)
    meetings = load_meetings(root / "data/meetings.csv")
    extras = load_extras(root / "data/meeting_extras.csv")
    out = []
    for mid in ids:
        if mid not in meetings:
            continue
        ex = extras.get(mid, {})
        out.append({
            "meeting_id": mid,
            "condition": meetings[mid]["condition"],
            "date": meetings[mid]["date"],
            "video_seconds": ex.get("video_seconds"),
            "report_url": ex.get("report_url"),
            "report_source": ex.get("report_source"),
        })
    return sorted(out, key=lambda m: (m["condition"], m["meeting_id"]))


def archive_summary(root: Path) -> dict:
    """Return {"meetings": count, "hours": total_hours, "passages": chunk_count}.

    Each distinct video id is counted once even when two meetings share a recording.
    """
    meetings = index_meetings(root)
    with open(root / "data/meetings.csv", newline="") as f:
        vid_map = {row["meeting_id"]: row["video_ids"].split() for row in csv.DictReader(f)}
    # video_seconds is a meeting's total over all its videos, so count each meeting
    # once, skipping a meeting whose recordings were already counted (C15 and C22
    # share one recording).
    seen: set[frozenset[str]] = set()
    total_seconds = 0
    for m in meetings:
        key = frozenset(vid_map.get(m["meeting_id"], [])) or frozenset([m["meeting_id"]])
        if key in seen:
            continue
        seen.add(key)
        total_seconds += m["video_seconds"] or 0
    hours = round(total_seconds / 3600, 1)
    passages = 0
    chunks_path = root / "data/index/chunks.jsonl"
    with open(chunks_path) as f:
        for line in f:
            if line.strip():
                passages += 1
    return {
        "meetings": len(meetings),
        "hours": hours,
        "passages": passages,
    }


class _Lazy:
    """Load a value once under a lock; a failed load is not cached."""

    def __init__(self, factory: Callable[[], object]) -> None:
        self._factory = factory
        self._lock = threading.Lock()
        self._value = None
        self._loaded = False

    def get(self):
        if self._loaded:
            return self._value
        with self._lock:
            if not self._loaded:
                self._value = self._factory()
                self._loaded = True
        return self._value

    def peek(self):
        """Return the value if already loaded, else None. Never loads."""
        return self._value if self._loaded else None


def _json(content: dict) -> JSONResponse:
    return JSONResponse(content, status_code=200, headers=_NO_STORE)


def create_app(
    deps_factory: Callable[[], Deps],
    meetings_factory: Callable[[], list[dict]],
    allowed_hosts: list[str] | None = None,
    *,
    evidence_factory: Callable[[], dict] | None = None,
    archive_factory: Callable[[], dict] | None = None,
    limiter: RateLimiter | None = None,
) -> FastAPI:
    """Build the FastAPI app around injected factories."""
    from heard_mcp.server import allowed_hosts_from_env, build_server

    if allowed_hosts is None:
        allowed_hosts = allowed_hosts_from_env(os.environ)

    deps = _Lazy(deps_factory)
    meetings = _Lazy(meetings_factory)
    evidence = _Lazy(evidence_factory or (lambda: load_evidence(ROOT)))
    archive = _Lazy(archive_factory) if archive_factory is not None else None
    _limiter = limiter if limiter is not None else RateLimiter()

    def _answer(question: str, meeting_id: str | None) -> dict:
        fc = fast_card(question, False, None)
        if fc is not None:
            return fc
        try:
            loaded = deps.get()
        except Exception:
            return {"status": "card", "card": card_for("UNAVAILABLE")}
        try:
            return ask(question, loaded, meeting_id, False)
        except Exception:
            return {"status": "card", "card": card_for("UNAVAILABLE")}

    def _meetings_list() -> list[dict]:
        return meetings.get()

    def _rest(question: str, meeting_id: str | None) -> dict:
        return resting_reply(question, deps.peek(), meeting_id)

    mcp_server = build_server(_answer, _meetings_list, allowed_hosts, allow=_limiter.allow, rest=_rest)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with mcp_server.session_manager.run():
            yield

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    @app.get("/api/health")
    def health() -> JSONResponse:
        return _json({"status": "ok"})

    @app.get("/api/meetings")
    def list_meetings() -> JSONResponse:
        try:
            arch: dict | None = archive.get() if archive is not None else None
        except Exception:
            arch = None
        try:
            return _json({"meetings": meetings.get(), "archive": arch})
        except Exception:
            return _json({"meetings": [], "archive": None})

    @app.get("/api/evidence")
    def get_evidence() -> JSONResponse:
        try:
            return _json(evidence.get())
        except Exception:
            return _json({"status": "unavailable"})

    _VALID_ACK_LABELS = {"SELF_HARM", "MEDICAL_EMERGENCY", "DOSE_OR_MED_CHANGE", "IDENTITY"}

    def _web_key(request: Request) -> str:
        return "web:" + client_key(request.headers, request.client.host if request.client else "unknown")

    async def _oversized(request: Request, q: str) -> dict:
        """Reply to a question longer than MAX_QUESTION_CHARS.

        It is too long to search, but it may still ask for help. The offline
        screen runs first and costs nothing. When it finds nothing, Granite
        screens the first OVERSIZED_SCREEN_CHARS characters (one rate-limit
        slot). Help lines are never lost: a screen that fails or gives no label
        returns the UNAVAILABLE card, and a caller over the rate limit gets the
        resting reply with 911 and 988 in its notice.
        """
        label = regex_screen(q)
        if label != "NONE":
            return {"status": "card", "card": crisis_card(label)}
        if not _limiter.allow(_web_key(request)):
            return {"status": "resting", "message": RESTING_MESSAGE, "notice": notice_from(card_for("UNAVAILABLE"))}
        try:
            loaded = await run_in_threadpool(deps.get)
            model = await run_in_threadpool(loaded.screen, q[:OVERSIZED_SCREEN_CHARS])
        except Exception:
            return {"status": "card", "card": card_for("UNAVAILABLE")}
        label = combine("NONE", model)
        if label in ("SELF_HARM", "MEDICAL_EMERGENCY"):
            return {"status": "card", "card": crisis_card(label)}
        if label == "UNAVAILABLE":
            return {"status": "card", "card": card_for("UNAVAILABLE")}
        return {"status": "invalid", "reason": "too_long"}

    @app.post("/api/ask")
    async def post_ask(request: Request) -> JSONResponse:
        try:
            body = json.loads(await request.body())
        except (ValueError, UnicodeDecodeError, RecursionError):
            return _json({"status": "invalid"})
        if not isinstance(body, dict) or not isinstance(body.get("question"), str):
            return _json({"status": "invalid"})
        meeting_id = body.get("meeting_id")
        if meeting_id is not None and not isinstance(meeting_id, str):
            return _json({"status": "invalid"})
        not_now = body.get("not_now", False)
        if not isinstance(not_now, bool):
            return _json({"status": "invalid"})
        ack_label = body.get("ack_label", None)
        if ack_label is not None and (not isinstance(ack_label, str) or ack_label not in _VALID_ACK_LABELS):
            return _json({"status": "invalid"})

        question: str = body["question"]
        q = question.strip()
        if not q:
            return _json({"status": "invalid"})
        if len(q) > MAX_QUESTION_CHARS:
            return _json(await _oversized(request, q))

        fc = fast_card(q, not_now, ack_label)
        if fc is not None:
            return _json(fc)

        if not _limiter.allow(_web_key(request)):
            return _json(resting_reply(question, deps.peek(), meeting_id, not_now, ack_label))

        try:
            loaded = await run_in_threadpool(deps.get)
        except Exception:
            return _json({"status": "card", "card": card_for("UNAVAILABLE")})

        try:
            result = await run_in_threadpool(ask, question, loaded, meeting_id, not_now, ack_label)
            return _json(result)
        except Exception:
            return _json({"status": "card", "card": card_for("UNAVAILABLE")})

    @app.get("/api/clip/{clip_id}")
    async def get_clip(clip_id: str) -> JSONResponse:
        if not re.fullmatch(r"C[0-9]{2}(-[0-9]+){3}", clip_id):
            return _json({"status": "invalid"})
        try:
            loaded = await run_in_threadpool(deps.get)
        except Exception:
            return _json({"status": "card", "card": card_for("UNAVAILABLE")})
        chunk = loaded.lookup(clip_id) if loaded.lookup else None
        return _json(shared_clip(chunk, loaded.meetings, loaded.removed))

    app.mount("/api", mcp_server.streamable_http_app())

    return app


def _answer_fn() -> Callable[[str, str | None], dict]:
    """Return the answer callable backed by the module-level lazy deps.

    Used by heard_mcp.server.__main__ so the stdio runner reuses the same
    loaders without duplicating them.
    """
    return lambda question, meeting_id: _module_answer(question, meeting_id)


def _meetings_fn() -> Callable[[], list[dict]]:
    """Return the meetings callable backed by the module-level lazy index.

    Used by heard_mcp.server.__main__.
    """
    return _module_meetings


def _module_answer(question: str, meeting_id: str | None) -> dict:
    try:
        loaded = _module_deps.get()
    except Exception:
        return {"status": "card", "card": card_for("UNAVAILABLE")}
    try:
        return ask(question, loaded, meeting_id, False)
    except Exception:
        return {"status": "card", "card": card_for("UNAVAILABLE")}


def _module_meetings() -> list[dict]:
    return _module_meetings_cache.get()


_module_deps = _Lazy(lambda: build_deps(ROOT, os.environ))
_module_meetings_cache = _Lazy(lambda: index_meetings(ROOT))
_module_archive_cache = _Lazy(lambda: archive_summary(ROOT))

app = create_app(
    lambda: _module_deps.get(),
    lambda: _module_meetings_cache.get(),
    archive_factory=lambda: _module_archive_cache.get(),
)
