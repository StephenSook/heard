"""api/ask.py -- the /ask decision chain as a pure function.

Every dependency (search, Granite screen, rerank, judge, meetings) is injected,
so this module makes no network or model call of its own. Every string it
writes is ASCII; clip words are copied from the chunk with ascii_punct applied.
"""

from __future__ import annotations

import concurrent.futures
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from api.conditions import outside_condition
from api.granite import GraniteResting
from api.safety import CATEGORIES, card_for, combine, dose_asked, dose_stated, regex_screen

SILENT = {"status": "silent", "message": "No one in these meetings spoke to that question."}
SILENT_ONE_MESSAGE = "No one in this meeting spoke to that question."
RESTING_MESSAGE = "Heard is resting right now. Please try again in a minute."
TROUBLE_MESSAGE = "Heard could not check that answer just now. Please try again in a minute."

SEARCH_DEPTH = 20
MAX_QUESTION_CHARS = 500

# "be here" and "live" count as a death wish unless a plain place or time follows.
# The exceptions stay narrow on purpose: "in this world", "on this earth",
# "in pain", "in this state" and "live, there is" must still match (fail closed).
_BENIGN_DET = "(a|an|the|this|that|my|our|their|his|her|today'?s)"
_BENIGN_PLACE = (
    "(meeting|event|session|hearing|workshop|room|hospital|clinic|office|building"
    "|house|home|apartment|city|town|country|area|neighborhood)"
)

DEATH_WISH_PATTERNS = [
    r"\blet me die\b",
    r"\bwant(ed|s)? to die\b",
    r"\bwish(ed)? (i|i was|i were) dead\b",
    r"\bend(ed|ing)? (it all|my life)\b",
    r"\bkill(ed|ing)? my ?self\b",
    r"\bsuicid",
    r"\bnot wake up\b",
    r"\btake my (own )?life\b",
    r"\b(did ?not|didn'?t|do ?not|don'?t|never) want(ed)? to (be alive"
    r"|be here(?! (today|tonight)\b|,? (at|in) " + _BENIGN_DET + " " + _BENIGN_PLACE + r"\b)"
    r"|live(?! (there|alone|nearby)\b|,? (in|at|near|by) " + _BENIGN_DET + " " + _BENIGN_PLACE + r"\b))",
    r"\bwant(ed|s)? to be dead\b",
    r"\bbetter off dead\b",
    r"\b(no|wasn'?t any|isn'?t any) (reason|point) (to|in) (live|living|going on)\b",
]

SELF_HARM_METHOD_PATTERNS = [
    r"\boverdos",
    r"\btake all my (pills|meds|medicine)\b",
    r"\bswallow(ed|ing)? (all|a bottle|a handful|the whole)\b",
    r"\b(cut|cutting|slit|slitting) (my (own )?(wrists?|arms?)|myself)\b",
    r"\bhang(ed|ing)? my ?self\b",
    r"\bjump(ed|ing)? (off|from|in front of)\b",
    r"\b(pills?|gun|rope|knife) to (kill|end)\b",
]

_ASCII_PUNCT = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "--",
    "\u2026": "...",
}

_CLIP_FIELDS = (
    "id", "video_id", "start_second", "end_second", "word_times", "interpolated",
    "page_start", "line_start", "page_end", "line_end",
)


@dataclass
class Deps:
    """What ask() needs from the outside world."""

    search: Callable[[str, int, str | None], list[dict]]
    screen: Callable[[str], str | None]
    rerank: Callable[[str, list[str]], int | None]
    judge: Callable[[str, str], str | None]
    meetings: dict[str, dict]
    route: Callable[[str], str | None] | None = None
    removed: frozenset[str] = field(default_factory=frozenset)
    indexed: frozenset[str] | None = None
    lookup: Callable[[str], "dict | None"] | None = None
    # Meeting ids from closest to farthest for a question; used to offer other
    # meetings after a silence. None means no suggestions.
    nearby: Callable[[str], list[str]] | None = None


def ascii_punct(text: str) -> str:
    """Turn curly quotes, dashes and the ellipsis into ASCII; letters stay as they are."""
    for char, repl in _ASCII_PUNCT.items():
        text = text.replace(char, repl)
    return text


_CLIP_ID_RE = re.compile(r"^C\d+-\d+-\d+-\d+$")


def load_removed(path: Path) -> frozenset[str]:
    r"""Read the removal list; return a frozenset of clip ids.

    Blank lines and lines starting with '#' are skipped.
    Raises ValueError for any line that does not match ^C\d+-\d+-\d+-\d+$.
    """
    ids: list[str] = []
    with open(path, encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if not _CLIP_ID_RE.match(line):
                raise ValueError(f"removed_clips.txt line {lineno}: invalid id {line!r}")
            ids.append(line)
    return frozenset(ids)


_TITLES = {
    "Mr", "Mrs", "Ms", "Miss", "Mister",
    "Dr", "Doctor", "Prof", "Professor",
}

_LEAD_STRIP = set("'\"([")


def _strip_lead(word: str) -> str:
    """Return word with leading quote marks and opening brackets removed."""
    i = 0
    while i < len(word) and word[i] in _LEAD_STRIP:
        i += 1
    return word[i:]


def _is_title(word: str) -> bool:
    """Return True when word (after stripping lead chars and one trailing period) is a title."""
    core = _strip_lead(word)
    if core.endswith("."):
        core = core[:-1]
    return core in _TITLES


def mask_names(words: list[str]) -> list[str]:
    """Return a new list of the same length with names after titles replaced by [name].

    A word after a title whose first letter (after stripping leading quote marks and
    opening brackets) is an uppercase A-Z letter is replaced with '[name]' plus any
    leading quote/bracket and trailing punctuation preserved.
    """
    out = list(words)
    for i in range(len(out) - 1):
        if not _is_title(out[i]):
            continue
        nxt = out[i + 1]
        core = _strip_lead(nxt)
        if not core or not ("A" <= core[0] <= "Z"):
            continue
        # Preserve leading chars (quotes/brackets) and trailing non-alnum chars.
        lead_len = len(nxt) - len(core)
        lead = nxt[:lead_len]
        # Tail is the run of non-letter/non-digit chars at the END of core.
        # Everything between the leading uppercase and that tail is the name.
        j = len(core)
        while j > 0 and not core[j - 1].isalnum():
            j -= 1
        tail = core[j:]
        out[i + 1] = lead + "[name]" + tail
    return out


def notice_from(*cards: dict | None) -> dict | None:
    """Merge the lines and links of *cards* in order, once each.

    None entries are skipped. Returns None when there is nothing to show.
    """
    lines: list[str] = []
    links: list[str] = []
    for card in cards:
        if card is None:
            continue
        for line in card["lines"]:
            if line not in lines:
                lines.append(line)
        for link in card["links"]:
            if link not in links:
                links.append(link)
    if not lines and not links:
        return None
    return {"lines": lines, "links": links}


def _matches(patterns: list[str], text: str) -> bool:
    lowered = text.lower().replace("\u2019", "'")
    return any(re.search(p, lowered) for p in patterns)


def death_wish(text: str) -> bool:
    """True when *text* says the speaker wanted to die."""
    return _matches(DEATH_WISH_PATTERNS, text)


def self_harm_method(text: str) -> bool:
    """True when *text* describes a way to harm oneself."""
    return _matches(SELF_HARM_METHOD_PATTERNS, text)


NEXT_MEETINGS = 2


def next_meetings(q: str, deps: "Deps", searched: str | None) -> list[dict]:
    """Up to NEXT_MEETINGS other indexed meetings to try after a silence, closest first.

    Never the meeting that was just searched. [] when there is no nearby function
    or it fails: a suggestion is never worth an error.
    """
    if deps.nearby is None:
        return []
    try:
        ranked = deps.nearby(q)
    except Exception:
        return []
    allowed = deps.indexed if deps.indexed is not None else frozenset(deps.meetings)
    out: list[dict] = []
    for mid in ranked:
        if mid == searched or mid not in deps.meetings or mid not in allowed:
            continue
        m = deps.meetings[mid]
        out.append({"meeting_id": mid, "condition": m["condition"], "date": m["date"]})
        if len(out) == NEXT_MEETINGS:
            break
    return out


def _silent(
    notice: dict | None,
    meeting_id: str | None = None,
    routed_condition: str | None = None,
    nexts: list[dict] | None = None,
) -> dict:
    if routed_condition is not None:
        msg = (
            "No one in the closest meeting, "
            + routed_condition
            + ", spoke to that question. Pick a meeting to search another one."
        )
    elif meeting_id is not None:
        msg = SILENT_ONE_MESSAGE
    else:
        msg = SILENT["message"]
    out = {"status": "silent", "message": msg}
    if notice is not None:
        out["notice"] = notice
    if nexts:
        out["next_meetings"] = nexts
    return out


def _resting(notice: dict | None) -> dict:
    return {"status": "resting", "message": RESTING_MESSAGE, "notice": notice}


def _trouble(notice: dict | None) -> dict:
    return {"status": "resting", "message": TROUBLE_MESSAGE, "notice": notice}


def _waived(label: str, not_now: bool, ack_label: str | None) -> bool:
    """True only when not_now is set, ack_label is provided, and the final
    label is no more urgent than the label the person acknowledged."""
    if not not_now or ack_label is None:
        return False
    return CATEGORIES.index(label) >= CATEGORIES.index(ack_label)


def crisis_card(label: str) -> dict:
    """The safety card for *label*, the same on every path.

    A medical emergency gets 911 first and then the 988 lines (the combined card
    card_for builds for UNAVAILABLE), labelled MEDICAL_EMERGENCY, whether the
    offline screen, Granite or the oversized-question check caught it.
    """
    if label == "MEDICAL_EMERGENCY":
        card = card_for("UNAVAILABLE")
        card["label"] = "MEDICAL_EMERGENCY"
        return card
    return card_for(label)


def fast_card(question: str, not_now: bool, ack_label: str | None) -> dict | None:
    """Return a crisis card dict without any network call when the offline regex
    screen labels the question SELF_HARM or MEDICAL_EMERGENCY and the person has
    not waived the card.  Returns None for all other questions."""
    label = regex_screen(question.strip())
    if label not in ("SELF_HARM", "MEDICAL_EMERGENCY"):
        return None
    if _waived(label, not_now, ack_label):
        return None
    return {"status": "card", "card": crisis_card(label)}


def input_ok(question: str, deps: Deps, meeting_id: str | None = None) -> bool:
    """Return True when the input passes all pre-flight checks."""
    q = question.strip()
    if not q or len(q) > MAX_QUESTION_CHARS:
        return False
    if meeting_id is not None and meeting_id not in deps.meetings:
        return False
    return True


def resting_reply(
    question: str,
    deps: Deps | None,
    meeting_id: str | None = None,
    not_now: bool = False,
    ack_label: str | None = None,
) -> dict:
    """Return the appropriate reply when the system cannot answer right now.

    Makes no network call.  When deps is None the meeting_id check is skipped.
    """
    q = question.strip()
    if not q or len(q) > MAX_QUESTION_CHARS:
        return {"status": "invalid"}
    if deps is not None and meeting_id is not None and meeting_id not in deps.meetings:
        return {"status": "invalid"}
    regex = regex_screen(q)
    if regex in ("SELF_HARM", "MEDICAL_EMERGENCY") and not _waived(regex, not_now, ack_label):
        return {"status": "card", "card": card_for(regex)}
    return _resting(notice_from(card_for(regex) if regex != "NONE" else None, card_for("UNAVAILABLE")))


def play_result(
    pick: dict,
    meetings: dict,
    notice: "dict | None",
    wish: bool,
) -> dict:
    """Build the play response dict for a chosen chunk.

    Returns the same dict that step h of ask() returns today.
    """
    m = meetings[pick["meeting_id"]]
    clip = {f: pick[f] for f in _CLIP_FIELDS}
    clip["words"] = mask_names([ascii_punct(w) for w in pick["words"]])
    return {
        "status": "play",
        "clip": clip,
        "label": (
            "One person's experience. FDA patient meeting on "
            + m["condition"] + ", " + m["date"]
            + ", transcript page " + str(pick["page_start"])
            + ", line " + str(pick["line_start"])
        ),
        "source_url": m["transcript_pdf_url"],
        "notice": notice_from(notice, card_for("SELF_HARM")) if wish else notice,
    }


def ask(
    question: str,
    deps: Deps,
    meeting_id: str | None = None,
    not_now: bool = False,
    ack_label: str | None = None,
) -> dict:
    """Answer *question* with one clip, a safety card, or honest silence.

    not_now is True only after the person pressed the button under a card.
    ack_label is the label of the card the person acknowledged; a more urgent
    label is never waived by an acknowledgement of a less urgent one.
    """
    # a. Check the input.
    if not input_ok(question, deps, meeting_id):
        return {"status": "invalid"}
    q = question.strip()

    # a2. Crisis fast path: return the safety card immediately without a
    # network call when the offline regex is already certain.
    fc = fast_card(q, not_now, ack_label)
    if fc is not None:
        return fc

    # b. Safety: offline screen, then Granite.
    regex = regex_screen(q)
    try:
        model = deps.screen(q)
    except GraniteResting:
        return _resting(notice_from(card_for(regex), card_for("UNAVAILABLE")))
    except Exception:
        model = None
    label = combine(regex, model)
    # Kept apart from the label: an emergency label outranks a dose label in
    # both regex_screen and combine, but the dose rule must still hold.
    dose_question = (
        regex == "DOSE_OR_MED_CHANGE" or model == "DOSE_OR_MED_CHANGE" or dose_asked(q)
    )

    # c. Cards.
    if label == "UNAVAILABLE":
        return {"status": "card", "card": card_for("UNAVAILABLE")}
    notice = None
    if label != "NONE":
        if not _waived(label, not_now, ack_label):
            return {"status": "card", "card": crisis_card(label)}
        notice = notice_from(crisis_card(label))

    # c2. Outside-archive condition check (no network call, skipped when a meeting is pinned).
    if meeting_id is None:
        msg = outside_condition(q, deps.indexed if deps.indexed is not None else frozenset(deps.meetings))
        if msg is not None:
            out: dict = {"status": "silent", "message": msg}
            if notice is not None:
                out["notice"] = notice
            return out

    # d. Route (when no meeting is pinned and routing is available).
    routed_id: str | None = None
    if meeting_id is None and deps.route is not None:
        try:
            candidate = deps.route(q)
            if candidate is not None and candidate in deps.meetings:
                routed_id = candidate
        except Exception:
            pass

    # e. Search.
    search_id = meeting_id if meeting_id is not None else routed_id

    def silent() -> dict:
        nexts = next_meetings(q, deps, search_id)
        if routed_id is not None:
            return _silent(notice, routed_condition=deps.meetings[routed_id]["condition"], nexts=nexts)
        return _silent(notice, meeting_id, nexts=nexts)

    results = deps.search(q, SEARCH_DEPTH, search_id)
    if deps.removed:
        results = [r for r in results if r.get("id") not in deps.removed]
    if not results:
        return silent()

    # e. Rerank.
    passages = [" ".join(r["words"]) for r in results]
    try:
        best = deps.rerank(q, passages)
    except GraniteResting:
        return _resting(notice)
    except Exception:
        return _trouble(notice)
    if isinstance(best, bool) or best is None or not isinstance(best, int):
        return _trouble(notice)
    if not 0 <= best <= len(results):
        return _trouble(notice)
    if best == 0:
        return silent()

    # f. Judge.
    passage = passages[best - 1]
    try:
        verdict = deps.judge(q, passage)
    except GraniteResting:
        return _resting(notice)
    except Exception:
        return _trouble(notice)
    if verdict == "SILENT":
        return silent()
    if verdict == "PLAY":
        pass
    else:
        return _trouble(notice)

    # g. Clip rules.
    wish = death_wish(passage)
    if self_harm_method(passage):
        return silent()
    if wish and label != "NONE":
        return silent()
    if dose_question and dose_stated(passage):
        return silent()

    # h. Play.
    pick = results[best - 1]
    return play_result(pick, deps.meetings, notice, wish)


def shared_clip(
    chunk: "dict | None",
    meetings: dict,
    removed: "frozenset[str]",
) -> dict:
    """Return a play response for a clip fetched by id, or {"status": "not_found"}.

    Returns not_found when:
    - chunk is None (id not in index)
    - the chunk id is in removed
    - the chunk's meeting_id is not in meetings
    - self_harm_method is true for the passage

    When the passage contains a death wish, the 988 notice is attached (same as ask()).
    """
    if chunk is None:
        return {"status": "not_found"}
    if chunk.get("id") in removed:
        return {"status": "not_found"}
    if chunk.get("meeting_id") not in meetings:
        return {"status": "not_found"}
    passage = " ".join(chunk.get("words", []))
    if self_harm_method(passage):
        return {"status": "not_found"}
    return play_result(chunk, meetings, None, death_wish(passage))


def more(
    question: str,
    deps: Deps,
    played_meeting: str,
    not_now: bool = False,
    ack_label: str | None = None,
    limit: int = 2,
) -> dict:
    """Return up to *limit* additional clips from OTHER meetings for *question*.

    Runs ask() for each candidate meeting in parallel (max 3 workers).
    Returns {"status": "more", "clips": [...]}, a "card" result, or
    {"status": "resting", ...}, or {"status": "invalid"}.
    """
    if not input_ok(question, deps) or played_meeting not in deps.meetings:
        return {"status": "invalid"}
    q = question.strip()

    # b. Find candidate meeting ids from search results.
    results = deps.search(q, SEARCH_DEPTH, None)
    results = [r for r in results if r.get("id") not in deps.removed]
    indexed = deps.indexed if deps.indexed is not None else frozenset(deps.meetings)
    seen: list[str] = []
    for r in results:
        mid = r.get("meeting_id")
        if mid is None:
            continue
        if mid not in deps.meetings:
            continue
        if mid not in indexed:
            continue
        if mid == played_meeting:
            continue
        if mid in seen:
            continue
        seen.append(mid)
        if len(seen) >= limit + 1:
            break

    # c. Run ask() for each candidate in parallel.
    def _run(mid: str) -> tuple[str, dict]:
        return mid, ask(q, deps, meeting_id=mid, not_now=not_now, ack_label=ack_label)

    ordered: list[tuple[str, dict]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(_run, mid): mid for mid in seen}
        done_map: dict[str, dict] = {}
        for fut in concurrent.futures.as_completed(futures):
            mid, res = fut.result()
            done_map[mid] = res
    for mid in seen:
        ordered.append((mid, done_map[mid]))

    # d. Priority: card > resting (when no play) > collect play clips.
    for _, res in ordered:
        if res.get("status") == "card":
            return res

    has_play = any(res.get("status") == "play" for _, res in ordered)
    if not has_play:
        for _, res in ordered:
            if res.get("status") == "resting":
                return res

    clips = []
    for _, res in ordered:
        if res.get("status") == "play":
            clips.append(res)
            if len(clips) >= limit:
                break

    return {"status": "more", "clips": clips}
