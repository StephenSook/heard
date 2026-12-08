Agent mode. Finish step 7a: the MCP server (heard_mcp/server.py) and its mount at /api/mcp in api/app.py are already committed. Write only tests/test_mcp.py and add B20b to bob_sessions/tasks.json. Do not edit heard_mcp/, api/ or any other file. Add no dependencies. Be brief: about 14 turns, no exploration beyond reading tests/test_app.py, heard_mcp/server.py and api/app.py.

This task is B20b. Its prompt is already at bob_sessions/prompts/20b-mcp-tests.md. Add B20b to bob_sessions/tasks.json (receipt slug 20b-mcp-tests, plan step "Step 7 (MCP tests)", prompt 20b-mcp-tests.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; body ends with the trailer "Bob-Task: B20b". No Co-authored-by line. No push. Stage named paths only. ASCII only.

1. tests/test_mcp.py (not marked ingest or model). Use "with TestClient(create_app(fake_deps_factory, fake_meetings_factory, allowed_hosts=[...])) as c:" so the lifespan runs; fakes as in tests/test_app.py (a play result for video_id "abc", start_second 10.0, end_second 20.0). POST to /api/mcp with headers content-type application/json and accept "application/json, text/event-stream". The tool result comes back as JSON text in result["content"][0]["text"] (parse it with json.loads). Tests:
   - {"jsonrpc": "2.0", "id": 1, "method": "tools/list"} returns tool names exactly {"list_meetings", "ask_heard"}, with no initialize call first;
   - tools/call ask_heard {"question": "How do you sleep?", "meeting_id": "C02"} returns status "play", watch_url "https://www.youtube.com/embed/abc?start=10&end=20", no "words" or "word_times" key in its clip, and the fake search saw meeting_id "C02";
   - through heard_mcp.server.build_server(fake_answer, fake_meetings, ["testserver"]) directly (async test with asyncio.run and "await server.call_tool(name, args)"): a clip with start_second 10.4 and end_second 19.2 gives a watch_url ending "?start=11&end=19"; start_second 10.2 and end_second 10.9 gives no watch_url; a card result and {"status": "resting", "message": "x", "notice": None} come back unchanged with no watch_url;
   - tools/call list_meetings returns the fake meetings list;
   - tools/list with header host "evil.example" gets status 421 or 403; with allowed_hosts ["heard.example"] and header host "heard.example" it gets 200;
   - /api/health, /api/meetings and /api/ask answer inside the same app as in tests/test_app.py;
   - allowed_hosts_from_env({"HEARD_ALLOWED_HOSTS": " a.example , ,b.example"}) ends with ["a.example", "b.example"];
   - "from mcp.server.fastmcp import FastMCP" works inside the test process.
   Never call pytest.skip or importorskip. Commit.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current, which fail until the runner adds the receipt and regenerates docs/BOB-LEDGER.md; never edit docs/ yourself. Reply with the commit list and the test count.
