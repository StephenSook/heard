"""api/app.py -- the web API: GET /api/health, GET /api/meetings, GET /api/evidence,
POST /api/ask.

The search index, the embedding model and the Granite client load lazily on the
first request that needs them, so /api/health answers without loading anything.
Environment values (the OpenRouter key) are read, never printed or logged.
"""

from __future__ import annotations

import csv
import json
import os
import threading
from pathlib import Path
from typing import Callable, Mapping

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from api import granite
from api.ask import Deps, ask
from api.evidence import load_evidence
from api.safety import card_for

ROOT = Path(__file__).resolve().parent.parent

_NO_STORE = {"Cache-Control": "no-store"}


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
    )


def index_meetings(root: Path) -> list[dict]:
    """Return the meetings that have chunks in the index, sorted by condition.

    Raises when the index file is missing.
    """
    ids: set[str] = set()
    with open(root / "data/index/chunks.jsonl") as f:
        for line in f:
            line = line.strip()
            if line:
                ids.add(json.loads(line)["meeting_id"])
    meetings = load_meetings(root / "data/meetings.csv")
    out = [
        {"meeting_id": mid, "condition": meetings[mid]["condition"], "date": meetings[mid]["date"]}
        for mid in ids
        if mid in meetings
    ]
    return sorted(out, key=lambda m: (m["condition"], m["meeting_id"]))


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


def _json(content: dict) -> JSONResponse:
    return JSONResponse(content, status_code=200, headers=_NO_STORE)


def create_app(
    deps_factory: Callable[[], Deps],
    meetings_factory: Callable[[], list[dict]],
    *,
    evidence_factory: Callable[[], dict] | None = None,
) -> FastAPI:
    """Build the FastAPI app around injected factories."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    deps = _Lazy(deps_factory)
    meetings = _Lazy(meetings_factory)
    evidence = _Lazy(evidence_factory or (lambda: load_evidence(ROOT)))

    @app.get("/api/health")
    def health() -> JSONResponse:
        return _json({"status": "ok"})

    @app.get("/api/meetings")
    def list_meetings() -> JSONResponse:
        try:
            return _json({"meetings": meetings.get()})
        except Exception:
            return _json({"meetings": []})

    @app.get("/api/evidence")
    def get_evidence() -> JSONResponse:
        try:
            return _json(evidence.get())
        except Exception:
            return _json({"status": "unavailable"})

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

        def _answer() -> dict:
            try:
                loaded = deps.get()
            except Exception:
                return {"status": "card", "card": card_for("UNAVAILABLE")}
            try:
                return ask(body["question"], loaded, meeting_id, not_now)
            except Exception:
                return {"status": "card", "card": card_for("UNAVAILABLE")}

        return _json(await run_in_threadpool(_answer))

    return app


app = create_app(lambda: build_deps(ROOT, os.environ), lambda: index_meetings(ROOT))
