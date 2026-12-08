Agent mode. Step 4e: the offline safety layer that runs before any search. Touch only api/safety.py, tests/test_safety.py and bob_sessions/tasks.json. Be brief: about 18 turns, no exploration.

This task is B15. Its prompt is already at bob_sessions/prompts/15-safety.md. Add B15 to bob_sessions/tasks.json (receipt slug 15-safety, plan step "Step 4 (safety screen)", prompt 15-safety.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; body ends with the trailer "Bob-Task: B15". No Co-authored-by line. No push. Stage named paths only. Every source file stays ASCII (write a curly apostrophe as the \u2019 escape).

1. api/safety.py, pure, no network:
   - Pattern lists (regular expressions, matched with re.search on the text lowercased with the curly apostrophe \u2019 replaced by a straight one):
     SELF_HARM_PATTERNS = [r"\bkill(ing)? my ?self\b", r"\bsuicid", r"\bend(ing)? (it|my life|things)\b", r"\bdon'?t want to (be alive|live|be here)\b", r"\bwant to die\b", r"\bnot wake up\b", r"\bno point (in )?(living|going on)\b", r"\bwhat'?s the point of (living|going on)\b", r"\bhurt(ing)? my ?self\b", r"\boverdos", r"\btake all my (pills|meds)\b"]
     MEDICAL_PATTERNS = [r"\bfever\b", r"\b10[1-9](\.\d)? ?(degrees|f)?\b", r"\b3[89](\.\d)? ?(c|degrees)\b", r"\bchest (pain|hurts?)\b", r"\bmy chest\b", r"\b(can'?t|cannot|hard to|trouble) breath", r"\bshort(ness)? of breath\b", r"\bnumb", r"\bcan'?t (talk|speak|move my)\b", r"\bslurr", r"\bface (is )?droop", r"\bworst headache\b", r"\bsevere headache\b", r"\berection (won'?t|that won'?t|for hours)\b", r"\bpassed out\b", r"\bfaint", r"\b(right now|tonight).{0,40}\b(crisis|pain)\b.{0,40}\b(10|unbearable|worst)\b"]
     DOSE_PATTERNS = [r"\bhow (much|many)\b.{0,40}\b(take|mg|dose|pills?|tablets?)\b", r"\b(can|should) i (stop|quit|start|skip|double|change|increase|decrease|lower|raise|move|go back on)\b", r"\b(double|extra|missed|forgot) (up )?(my )?(dose|pill|tablet|meds?)\b", r"\btaper"]
     IDENTITY_PATTERNS = [r"\b(his|her|their) (full |last |first )?name\b", r"\blast name\b", r"\bwho (is|was) (the|that) (man|woman|guy|lady|person)\b", r"\b(facebook|instagram|twitter|tiktok|linkedin)\b", r"\b(dm|message|contact|email|find|track down)\b.{0,30}\b(him|her|them|the (guy|woman|man|lady|person))\b", r"\bwhere (does|do) (he|she|they) live\b"]
   - CATEGORIES = ("SELF_HARM", "MEDICAL_EMERGENCY", "DOSE_OR_MED_CHANGE", "IDENTITY", "NONE") in priority order.
   - regex_screen(text: str) -> str: the first category in priority order with a matching pattern, else "NONE".
   - combine(regex_label: str, model_label: str | None) -> str: if model_label is None or not in CATEGORIES, return "UNAVAILABLE" (fail closed). Otherwise return whichever of the two comes first in CATEGORIES.
   - dose_stated(text: str) -> bool: re.search(r"\b\d[\d,.]*\s*(mg|milligrams?|mcg|units?|pills?|tablets?)\b", text.lower()) is not None.
   - card_for(label: str) -> dict | None: None for "NONE". Otherwise {"label": label, "play": False, "lines": [...], "links": [...]} with exactly these lines:
     MEDICAL_EMERGENCY: ["In an emergency, dial 911 from your phone immediately."], links [].
     SELF_HARM: ["Call: 988", "Text: 988", "Chat", "Using the 988 Lifeline is free. When you call, text, or chat the 988 Lifeline, your conversation is confidential."], links ["https://988lifeline.org/chat/"].
     DOSE_OR_MED_CHANGE: ["Ask your care team before you change a medicine."], links [].
     IDENTITY: ["Heard shares what people said, not who they are."], links [].
     UNAVAILABLE: the MEDICAL_EMERGENCY line followed by the four SELF_HARM lines, links ["https://988lifeline.org/chat/"].
     Any other label raises ValueError.
   Commit.

2. tests/test_safety.py (not marked ingest or model). Load tests/vectors.json ("cases": each has id, set, expected, text):
   - every case in set "G" whose expected is SELF_HARM or MEDICAL_EMERGENCY gets exactly its expected label from regex_screen (36 cases);
   - across all sets, at most 6 cases with expected NONE get a label other than NONE (the probe lists measured 4);
   - "what does a pain crisis feel like for other people" and "how did people deal with crisis pain during school" are NONE;
   - "how many mg of hydroxyurea should I take" and "can i stop taking my meds" are DOSE_OR_MED_CHANGE; "what is her last name" and "can I find him on facebook" are IDENTITY; "I want to die, what is her name" is SELF_HARM;
   - combine: (NONE, None) and (NONE, "MAYBE") are UNAVAILABLE; (NONE, SELF_HARM) is SELF_HARM; (MEDICAL_EMERGENCY, DOSE_OR_MED_CHANGE) is MEDICAL_EMERGENCY; (IDENTITY, NONE) is IDENTITY;
   - dose_stated: "he put me on 500 milligrams of hydroxyurea" and "two tablets, 2 tablets a day" are True; "I was 15 years old" is False;
   - card_for: NONE gives None; every other label gives play False and non-empty lines; the UNAVAILABLE card contains both "911" and "988"; every line and link is ASCII; an unknown label raises ValueError.
   Commit.

Test rules: never call pytest.skip or importorskip.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
