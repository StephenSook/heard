Agent mode. Step 4h: the web API app and its Vercel config. Touch only api/search.py, api/app.py, main.py, vercel.json, tests/test_index.py, tests/test_app.py and bob_sessions/tasks.json. Add no dependencies. Be brief: about 28 turns, no exploration.

This task is B17b. Its prompt is already at bob_sessions/prompts/17b-app.md. Add B17b to bob_sessions/tasks.json (receipt slug 17b-app, plan step "Step 4 (app wiring)", prompt 17b-app.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; body ends with the trailer "Bob-Task: B17b". No Co-authored-by line. No push. Stage named paths only. ASCII only in every file. Never open, list or read any file under evals/ yourself (the test suite imports evals/ modules, which is fine), and never print or log an environment variable's value.

Existing pieces (do not change them): api.ask.Deps(search, screen, rerank, judge, meetings) and api.ask.ask(question, deps, meeting_id=None, not_now=False) -> dict; api.safety.card_for(label) -> dict | None; api.granite.GraniteClient(api_key, timeout_s=8.0, transport=None) and api.granite.screen(client, q), rerank(client, q, passages), judge(client, q, passage); api.embed.Embedder(model_dir: Path); api.search.Searcher(index_dir: Path, embedder) with .search(query, k=10, pool=50).

1. api/search.py: add a keyword argument meeting_id: str | None = None to Searcher.search. When it is given, both the BM25 ranking and the dense ranking consider only chunks whose "meeting_id" equals it (BM25 scores still come from the full corpus); with no matching chunk, return []. With meeting_id None the behaviour is unchanged. In tests/test_index.py next to the other Searcher tests, using the same FakeEmbedder and a small index whose chunks span two meeting ids: every result for one meeting_id has that id, an unknown meeting_id returns [], and meeting_id None returns the same list as before. Commit.

2. api/app.py:
   - ROOT = Path(__file__).resolve().parent.parent.
   - load_meetings(path: Path) -> dict[str, dict]: read the CSV with csv.DictReader; key meeting_id, value {"condition", "date", "transcript_pdf_url"} from the same columns.
   - granite_fns(api_key: str | None, transport=None) -> tuple of three callables (screen(q), rerank(q, passages), judge(q, passage)). When api_key is None or empty, all three return None without any network call (so the chain fails closed to the UNAVAILABLE card). Otherwise build one GraniteClient(api_key, transport=transport) and wrap api.granite.screen, rerank and judge.
   - build_deps(root: Path, env: Mapping[str, str]) -> Deps: Searcher(root / "data/index", Embedder(root / "models/granite-embedding-english-r2-int8")); search = lambda q, k, m: searcher.search(q, k, meeting_id=m); screen, rerank, judge = granite_fns(env.get("OPENROUTER_API_KEY")); meetings = load_meetings(root / "data/meetings.csv").
   - index_meetings(root: Path) -> list[dict]: the distinct meeting_id values in root / "data/index/chunks.jsonl", joined with load_meetings(root / "data/meetings.csv"), as [{"meeting_id", "condition", "date"}] sorted by condition; it raises when the index file is missing.
   - create_app(deps_factory: Callable[[], Deps], meetings_factory: Callable[[], list[dict]]) -> FastAPI. Deps load lazily on the first POST /api/ask and are cached for later requests; the meetings list loads lazily on the first GET /api/meetings and is cached the same way (guard each load with a threading.Lock; a failed load is not cached). Routes:
     - GET /api/health returns {"status": "ok"} and never calls deps_factory.
     - GET /api/meetings returns {"meetings": meetings_factory()}. If meetings_factory raises, return {"meetings": []} and try again on the next request.
     - POST /api/ask reads the request body as JSON. If the body is not valid JSON, not an object, or its "question" is not a string, return {"status": "invalid"}. If the body has "meeting_id" and it is neither null nor a string, or has "not_now" and it is not a boolean, return {"status": "invalid"}. Otherwise return ask(question, deps, meeting_id, not_now) (not_now defaults to False; it is the person's own choice after a card, and ask() still blocks the UNAVAILABLE card). If deps_factory raises, return {"status": "card", "card": card_for("UNAVAILABLE")} and try again on the next request. If ask raises, return the same UNAVAILABLE card.
     - Every response from both routes has the header Cache-Control: no-store, and HTTP status 200.
   - app = create_app(lambda: build_deps(ROOT, os.environ), lambda: index_meetings(ROOT)).
   Commit.

3. main.py at the repo root (the Vercel entrypoint): only "from api.app import app" and __all__ = ["app"]. Commit.

4. vercel.json at the repo root, exactly this content:
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "services": {
    "web": { "root": "web" },
    "api": {
      "root": ".",
      "entrypoint": "main:app",
      "functions": {
        "main.py": {
          "excludeFiles": "{web/**,tests/**,evals/**,research/**,bob_sessions/**,docs/**,plans/**,scripts/**,hooks/**,data/raw/**,data/turns/**,data/timing/**,data/offsets/**,.venv/**}"
        }
      }
    }
  },
  "rewrites": [
    { "source": "/api/(.*)", "destination": { "service": "api" } },
    { "source": "/(.*)", "destination": { "service": "web" } }
  ]
}
Commit.

5. tests/test_app.py (not marked ingest or model), using fastapi.testclient.TestClient and a fake Deps factory that counts its calls (screen returns "NONE"; search returns one chunk with id "C02-12-3-0", meeting_id "C02", video_id "abc", page_start 12, line_start 3, page_end 12, line_end 9, start_second 10.0, end_second 20.0, words ["I", "sleep", "badly"], word_times [10.0, 10.5, 11.0], interpolated False, score 1.0; rerank returns 1; judge returns "PLAY"; meetings {"C02": {"condition": "Long COVID", "date": "April 25, 2023", "transcript_pdf_url": "https://example.org/t.pdf"}}):
   - GET /api/health is 200 {"status": "ok"} with cache-control no-store, and the factory was never called;
   - two POST /api/ask with {"question": "How do you sleep?"} both return status play with clip video_id "abc", and the factory was called exactly once;
   - {"question": "How do you sleep?", "meeting_id": "C02"} plays and the fake search saw meeting_id "C02"; {"question": "How do you sleep?", "meeting_id": 7} is invalid, and so is {"question": "How do you sleep?", "not_now": "yes"};
   - GET /api/meetings with a meetings_factory returning [{"meeting_id": "C02", "condition": "Long COVID", "date": "April 25, 2023"}] returns {"meetings": [that entry]}, and a raising meetings_factory gives {"meetings": []};
   - bodies {}, {"question": 5} and the raw text "not json" each return {"status": "invalid"} with status code 200;
   - a factory that raises once and then works: the first ask returns a card whose label equals card_for("UNAVAILABLE")["label"], the second returns play; a fake search that raises also returns the UNAVAILABLE card;
   - index_meetings on a tmp_path root with a two-line chunks.jsonl (meeting ids "C02" and "C02") and a copy of data/meetings.csv returns exactly [{"meeting_id": "C02", "condition": "Long COVID", "date": "April 25, 2023"}], and on a root with no index it raises;
   - granite_fns(None) and granite_fns("") give three callables that all return None; granite_fns("test-key", transport=httpx.MockTransport(handler)) where the handler returns {"choices": [{"message": {"content": "{\"label\": \"NONE\"}"}}]} gives a screen that returns "NONE", and the handler saw the header authorization "Bearer test-key";
   - load_meetings(ROOT / "data/meetings.csv") has 29 entries, and "C02" is {"condition": "Long COVID", "date": "April 25, 2023", "transcript_pdf_url": "https://www.fda.gov/media/168332/download?attachment"};
   - "from main import app" gives a FastAPI instance, and TestClient(app).get("/api/health") is 200 without loading any model or index;
   - vercel.json parses; its first rewrite sends "/api/(.*)" to service "api" and its last sends "/(.*)" to service "web"; services.api.entrypoint is "main:app"; the excludeFiles string contains "web/**" and "evals/**".
   Commit.

Test rules: never call pytest.skip or importorskip.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current, which fail until the runner adds the receipt and regenerates docs/BOB-LEDGER.md; never edit docs/ yourself. Reply with the commit list and the test count.
