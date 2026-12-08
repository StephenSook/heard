Agent mode. A security review found two problems in the B22 rate limit: every MCP caller shares one bucket under the key "mcp", so one caller can lock out everyone else's MCP calls, and a web caller whose x-forwarded-for header reads "mcp" lands in that same bucket. Fix both. Touch only api/app.py, heard_mcp/server.py, tests/test_app.py, tests/test_mcp.py and bob_sessions/tasks.json. Add no dependencies. Be brief: about 18 turns. Do not read the MCP SDK; the pattern you need is below. Read only api/app.py, heard_mcp/server.py and the first 60 lines of tests/test_mcp.py. An earlier run (B22b) spent all its turns reading the SDK and changed nothing.

This task is B22c. Its prompt is already at bob_sessions/prompts/22c-rate-limit-keys.md. Add B22c to bob_sessions/tasks.json (receipt slug 22c-rate-limit-keys, plan step "Step 6 (deploy hardening)", prompt 22c-rate-limit-keys.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>", at most 72 characters; body ends with the trailer "Bob-Task: B22c". No Co-authored-by line. No push. Stage named paths only. ASCII only. Do not change api/ask.py, api/search.py, api/granite.py, api/safety.py, api/embed.py, api/ratelimit.py, evals/ or data/.

How a tool reaches the HTTP request in this SDK (mcp 1.30, verified): add a parameter annotated with Context (from mcp.server.fastmcp import Context) and FastMCP injects it. ctx.request_context raises ValueError outside a request, and ctx.request_context.request is the Starlette Request over HTTP and None over stdio. Use exactly:

    def _caller(ctx) -> str:
        try:
            req = ctx.request_context.request if ctx is not None else None
        except ValueError:
            req = None
        if req is None or not hasattr(req, "headers"):
            return "mcp:stdio"
        host = req.client.host if getattr(req, "client", None) else "unknown"
        return "mcp:" + client_key(req.headers, host)

and declare the tool as def ask_heard(question: str, meeting_id: str | None = None, ctx: Context | None = None) -> dict.

1. heard_mcp/server.py: build_server gets a new keyword argument allow: Callable[[str], bool] | None = None. ask_heard takes the MCP SDK's Context (ctx) as its last parameter, as the SDK documents, and computes caller = "mcp:" + client_key(request.headers, request.client.host if request.client else "unknown") when the context carries an HTTP request, else "mcp:stdio". When allow is given and allow(caller) is False, ask_heard returns {"status": "resting", "message": RESTING_MESSAGE, "notice": None} (import RESTING_MESSAGE from api.ask and client_key from api.ratelimit) without calling answer. The tool's name, description and output for every other case stay the same. In tests/test_mcp.py add: with an allow that refuses, ask_heard returns status "resting" and never calls the answer function; with no allow, behaviour is unchanged. Run .venv/bin/python -m pytest -q tests/test_mcp.py. Commit.

2. api/app.py: remove the limiter check from _answer. Pass allow=_limiter.allow to build_server. In POST /api/ask use the key "web:" + client_key(...), so no header value can reach an MCP key. In tests/test_app.py add: a POST /api/ask with x-forwarded-for "mcp" does not use up an MCP caller's budget (with RateLimiter(per_client=1), one web call with that header, then one MCP-keyed allow("mcp:1.2.3.4") still returns True). Run .venv/bin/python -m pytest -q. Commit.

Before the last commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current, which fail until the runner adds the receipt and regenerates docs/BOB-LEDGER.md; never edit docs/ yourself. Reply with the commit list and the check results.
