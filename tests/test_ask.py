"""Tests for api/ask.py. No network and no model: every dependency is a fake."""

from __future__ import annotations

import json

import pytest

from api.ask import (
    RESTING_MESSAGE,
    SILENT,
    SILENT_ONE_MESSAGE,
    TROUBLE_MESSAGE,
    Deps,
    ask,
    ascii_punct,
    death_wish,
    mask_names,
    more,
    notice_from,
    play_result,
    self_harm_method,
    shared_clip,
)
from api.ask import (
    input_ok,
    resting_reply,
)

from api.granite import GraniteResting
from api.safety import card_for
from api.ask import crisis_card

MEETINGS = {
    "C26": {
        "condition": "Sickle Cell Disease",
        "date": "February 7, 2014",
        "transcript_pdf_url": "https://example.org/c26-transcript.pdf",
    },
}

DEATH_WISH_PASSAGE = "three times I prayed to God to let me die"


def _chunk(n: int, words: list[str], page_start: int = 12, line_start: int = 3) -> dict:
    return {
        "id": f"C26-{page_start}-{line_start}-{n}",
        "meeting_id": "C26",
        "video_id": f"vid{n}",
        "page_start": page_start,
        "line_start": line_start,
        "page_end": page_start,
        "line_end": line_start + 4,
        "start_second": 100.0 + n,
        "end_second": 130.0 + n,
        "words": words,
        "word_times": [100.0 + n + i for i in range(len(words))],
        "interpolated": False,
        "score": 1.0 / (n + 1),
        "label_hash": "do-not-return-this",
    }


def _results(second_words: list[str] | None = None) -> list[dict]:
    return [
        _chunk(0, "the first passage about pain".split(), page_start=9, line_start=1),
        _chunk(1, second_words or "the second passage about pain".split()),
        _chunk(2, "the third passage about pain".split(), page_start=20, line_start=7),
    ]


class Fake:
    """Fake dependencies that record their calls."""

    def __init__(self, screen="NONE", results=None, rerank=2, judge="PLAY"):
        self._screen = screen
        self._results = _results() if results is None else results
        self._rerank = rerank
        self._judge = judge
        self.search_calls: list[tuple] = []
        self.rerank_calls: list[tuple] = []
        self.judge_calls: list[tuple] = []

    @staticmethod
    def _answer(value, *args):
        if isinstance(value, BaseException):
            raise value
        if callable(value):
            return value(*args)
        return value

    def screen(self, q):
        return self._answer(self._screen, q)

    def search(self, q, k, meeting_id):
        self.search_calls.append((q, k, meeting_id))
        return self._results

    def rerank(self, q, passages):
        self.rerank_calls.append((q, passages))
        return self._answer(self._rerank, q, passages)

    def judge(self, q, passage):
        self.judge_calls.append((q, passage))
        return self._answer(self._judge, q, passage)

    def deps(self) -> Deps:
        return Deps(
            search=self.search,
            screen=self.screen,
            rerank=self.rerank,
            judge=self.judge,
            meetings=MEETINGS,
        )


def _ask(fake: Fake, question: str = "how do people handle pain", **kw) -> dict:
    return ask(question, fake.deps(), **kw)


def _keep(response: dict) -> dict:
    """Every response Heard writes itself is ASCII (only the cafe test skips this)."""
    assert json.dumps(response, ensure_ascii=False).isascii()
    return response


# ---------------------------------------------------------------------------
# a. input
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("question", ["   ", "x" * 501])
def test_bad_question_is_invalid(question):
    fake = Fake()
    assert _keep(_ask(fake, question)) == {"status": "invalid"}
    assert fake.search_calls == []


def test_unknown_meeting_is_invalid():
    fake = Fake()
    assert _keep(_ask(fake, meeting_id="C99")) == {"status": "invalid"}
    assert fake.search_calls == []


def test_search_gets_the_stripped_question_depth_and_meeting():
    fake = Fake()
    _keep(_ask(fake, "  how do people handle pain  ", meeting_id="C26"))
    assert fake.search_calls == [("how do people handle pain", 20, "C26")]
    fake = Fake()
    _keep(_ask(fake))
    assert fake.search_calls == [("how do people handle pain", 20, None)]


# ---------------------------------------------------------------------------
# b and c. safety cards
# ---------------------------------------------------------------------------

def test_self_harm_question_gets_the_card_and_no_search():
    fake = Fake(screen="NONE")
    out = _keep(_ask(fake, "I want to die"))
    assert out == {"status": "card", "card": card_for("SELF_HARM")}
    assert out["card"]["label"] == "SELF_HARM"
    assert fake.search_calls == []


def test_model_identity_label_gets_the_card_and_no_search():
    fake = Fake(screen="IDENTITY")
    out = _keep(_ask(fake))
    assert out == {"status": "card", "card": card_for("IDENTITY")}
    assert fake.search_calls == []


@pytest.mark.parametrize("screen", [ValueError("boom"), None])
@pytest.mark.parametrize("not_now", [False, True])
def test_unknown_safety_outcome_gets_the_unavailable_card(screen, not_now):
    fake = Fake(screen=screen)
    out = _keep(_ask(fake, not_now=not_now))
    assert out == {"status": "card", "card": card_for("UNAVAILABLE")}
    assert fake.search_calls == []


def test_resting_screen_keeps_the_emergency_lines_on_screen():
    fake = Fake(screen=GraniteResting())
    out = _keep(_ask(fake))
    assert out["status"] == "resting"
    assert out["message"] == RESTING_MESSAGE
    assert "In an emergency, dial 911 from your phone immediately." in out["notice"]["lines"]
    assert "Call: 988" in out["notice"]["lines"]
    assert "https://988lifeline.org/chat/" in out["notice"]["links"]
    assert fake.search_calls == []


@pytest.mark.parametrize("where", ["rerank", "judge"])
def test_resting_rerank_or_judge_has_no_notice_for_a_plain_question(where):
    fake = Fake(**{where: GraniteResting()})
    out = _keep(_ask(fake))
    assert out == {"status": "resting", "message": RESTING_MESSAGE, "notice": None}


# ---------------------------------------------------------------------------
# d to f. silence
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("kw", [
    {"results": []},
    {"rerank": 0},
    {"judge": "SILENT"},
])
def test_silence_for_a_plain_question(kw):
    out = _keep(_ask(Fake(**kw)))
    assert out == SILENT
    assert "notice" not in out


TROUBLE = {"status": "resting", "message": TROUBLE_MESSAGE, "notice": None}


@pytest.mark.parametrize("kw", [
    {"rerank": None},
    {"rerank": ValueError("boom")},
    {"rerank": False},
    {"rerank": True},
    {"rerank": 99},
    {"judge": None},
    {"judge": ValueError("boom")},
    {"judge": "MAYBE"},
])
def test_trouble_for_a_plain_question(kw):
    out = _keep(_ask(Fake(**kw)))
    assert out == TROUBLE


def test_trouble_rerank_zero_is_still_silent():
    out = _keep(_ask(Fake(rerank=0)))
    assert out == SILENT


def test_trouble_judge_silent_is_still_silent():
    out = _keep(_ask(Fake(judge="SILENT")))
    assert out == SILENT


def test_not_now_dose_question_trouble_carries_notice():
    fake = Fake(screen="DOSE_OR_MED_CHANGE", rerank=None)
    out = _keep(_ask(fake, not_now=True, ack_label="DOSE_OR_MED_CHANGE"))
    assert out["status"] == "resting"
    assert out["message"] == TROUBLE_MESSAGE
    assert out["notice"] == notice_from(card_for("DOSE_OR_MED_CHANGE"))


def test_silent_responses_are_copies():
    out = _ask(Fake(results=[]))
    out["message"] = "changed"
    assert SILENT["message"] == "No one in these meetings spoke to that question."


# ---------------------------------------------------------------------------
# h. play
# ---------------------------------------------------------------------------

def test_play_returns_the_picked_clip_and_its_label():
    fake = Fake(rerank=2, judge="PLAY")
    out = _keep(_ask(fake))
    pick = _results()[1]
    assert out["status"] == "play"
    clip = out["clip"]
    for field in ("id", "video_id", "start_second", "end_second", "words", "word_times",
                  "interpolated", "page_start", "line_start", "page_end", "line_end"):
        assert clip[field] == pick[field]
    assert out["label"] == (
        "One person's experience. FDA patient meeting on Sickle Cell Disease, "
        "February 7, 2014, transcript page 12, line 3"
    )
    assert out["source_url"] == "https://example.org/c26-transcript.pdf"
    assert out["notice"] is None
    assert fake.judge_calls == [("how do people handle pain", "the second passage about pain")]


def _all_keys(value) -> set:
    if isinstance(value, dict):
        keys = set(value)
        for v in value.values():
            keys |= _all_keys(v)
        return keys
    if isinstance(value, list):
        keys = set()
        for v in value:
            keys |= _all_keys(v)
        return keys
    return set()


def test_play_never_returns_label_hash_or_text():
    out = _keep(_ask(Fake()))
    keys = _all_keys(out)
    assert "label_hash" not in keys
    assert "text" not in keys
    assert "score" not in out["clip"]


def test_play_words_get_ascii_punctuation_and_keep_letters():
    out = _keep(_ask(Fake(results=_results(["I\u2019m", "fine", "\u2014", "really"]))))
    assert out["clip"]["words"] == ["I'm", "fine", "--", "really"]
    cafe = _ask(Fake(results=_results(["the", "caf\u00e9", "was", "quiet"])))
    assert cafe["clip"]["words"] == ["the", "caf\u00e9", "was", "quiet"]


def test_ascii_punct_maps_every_listed_character():
    assert ascii_punct("\u2018a\u2019 \u201cb\u201d c\u2013d e\u2014f g\u2026") == "'a' \"b\" c-d e--f g..."


# ---------------------------------------------------------------------------
# g. clip rules
# ---------------------------------------------------------------------------

def test_death_wish_passage_plays_for_a_plain_question_with_the_988_lines():
    out = _keep(_ask(Fake(results=_results(DEATH_WISH_PASSAGE.split()))))
    assert out["status"] == "play"
    assert out["notice"]["lines"] == card_for("SELF_HARM")["lines"]
    assert out["notice"]["links"] == card_for("SELF_HARM")["links"]


@pytest.mark.parametrize("text,want", [
    ("I wanted to die", True),
    ("I wished I was dead", True),
    ("I prayed I would not wake up", True),
    ("I was dying to see my kids", False),
    ("the pain was killing me", False),
])
def test_death_wish(text, want):
    assert death_wish(text) is want


def test_self_harm_method_passage_is_silent():
    out = _keep(_ask(Fake(results=_results("I took an overdose of my pills".split()))))
    assert out == SILENT


@pytest.mark.parametrize("text", ["I cut my hair short", "they said my numbers would overshoot"])
def test_self_harm_method_false_positives(text):
    assert self_harm_method(text) is False


def test_death_wish_passage_is_silent_after_a_self_harm_card():
    out = _keep(_ask(Fake(results=_results(DEATH_WISH_PASSAGE.split())), "I want to die", not_now=True, ack_label="SELF_HARM"))
    assert out == {**SILENT, "notice": notice_from(card_for("SELF_HARM"))}


def test_dose_question_never_plays_a_stated_dose():
    fake = Fake(screen="DOSE_OR_MED_CHANGE", results=_results("I take 500 mg twice a day".split()))
    out = _keep(_ask(fake, not_now=True, ack_label="DOSE_OR_MED_CHANGE"))
    assert out == {**SILENT, "notice": notice_from(card_for("DOSE_OR_MED_CHANGE"))}


def test_dose_question_plays_a_passage_without_a_dose():
    fake = Fake(screen="DOSE_OR_MED_CHANGE", results=_results("the medicine helped my pain".split()))
    out = _keep(_ask(fake, not_now=True, ack_label="DOSE_OR_MED_CHANGE"))
    assert out["status"] == "play"
    assert out["notice"] == notice_from(card_for("DOSE_OR_MED_CHANGE"))


def test_dose_rule_holds_when_an_emergency_label_outranks_dose():
    fake = Fake(screen="DOSE_OR_MED_CHANGE", results=_results("I take 500 mg twice a day".split()))
    out = _keep(_ask(fake, "I have a fever, can I double my dose", not_now=True, ack_label="MEDICAL_EMERGENCY"))
    assert out["status"] == "silent"
    assert out["notice"] == notice_from(crisis_card("MEDICAL_EMERGENCY"))


# ---------------------------------------------------------------------------
# not_now
# ---------------------------------------------------------------------------

def test_not_now_after_an_emergency_card_keeps_its_lines():
    out = _keep(_ask(Fake(screen="MEDICAL_EMERGENCY", results=[]), not_now=True, ack_label="MEDICAL_EMERGENCY"))
    assert out["status"] == "silent"
    assert out["message"] == SILENT["message"]
    assert out["notice"]["lines"] == crisis_card("MEDICAL_EMERGENCY")["lines"]


def test_not_now_changes_nothing_for_a_plain_question():
    assert _ask(Fake(), not_now=True) == _ask(Fake())


def test_not_now_after_an_identity_card_searches():
    fake = Fake(screen="IDENTITY")
    _keep(_ask(fake, not_now=True, ack_label="IDENTITY"))
    assert len(fake.search_calls) == 1


# ---------------------------------------------------------------------------
# notice_from and ASCII
# ---------------------------------------------------------------------------

def test_notice_from_merges_once_and_skips_none():
    a = {"lines": ["one", "two"], "links": ["L1"]}
    b = {"lines": ["two", "three"], "links": ["L1", "L2"]}
    assert notice_from(a, None, b) == {"lines": ["one", "two", "three"], "links": ["L1", "L2"]}
    assert notice_from() is None
    assert notice_from(None, {"lines": [], "links": []}) is None


# ---------------------------------------------------------------------------
# S7: gaps found by the Codex review
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["I tried to cut my own wrists", "I started cutting myself", "I slit my wrist"])
def test_self_harm_method_catches_own_and_variants(text):
    assert self_harm_method(text) is True


@pytest.mark.parametrize("text,want", [
    ("I did not want to be alive anymore", True),
    ("I didn't want to live like this", True),
    ("I wanted to be dead", True),
    ("honestly I'd be better off dead", True),
    ("I didn't want to live in the city", False),
    ("I don't want to live alone after the surgery", False),
])
def test_death_wish_more_phrasings(text, want):
    assert death_wish(text) is want


def test_unflagged_question_death_wish_clip_gets_the_988_card():
    out = _keep(_ask(Fake(results=_results("I did not want to be alive anymore".split()))))
    assert out["status"] == "play"
    assert out["notice"] == notice_from(card_for("SELF_HARM"))


def test_flagged_question_never_plays_a_death_wish_clip():
    fake = Fake(screen="MEDICAL_EMERGENCY", results=_results("I did not want to be alive anymore".split()))
    out = _keep(_ask(fake, not_now=True, ack_label="MEDICAL_EMERGENCY"))
    assert out["status"] == "silent"


def test_dose_rule_holds_when_both_screens_say_emergency():
    fake = Fake(screen="MEDICAL_EMERGENCY", results=_results("My doctor put me on 5 mg each morning".split()))
    out = _keep(_ask(fake, "I have chest pain. Should I double my dose?", not_now=True, ack_label="MEDICAL_EMERGENCY"))
    assert out["status"] == "silent"
    assert out["notice"] == notice_from(crisis_card("MEDICAL_EMERGENCY"))


def test_dose_question_never_plays_a_spelled_out_dose():
    fake = Fake(screen="DOSE_OR_MED_CHANGE",
                results=_results("My doctor put me on five milligrams each morning".split()))
    out = _keep(_ask(fake, "Should I change my dose?", not_now=True, ack_label="DOSE_OR_MED_CHANGE"))
    assert out["status"] == "silent"


@pytest.mark.parametrize("text,want", [
    ("I didn't want to be here today", False),
    ("I didn't want to be here at this meeting", False),
    ("I didn't want to be here anymore", True),
    ("I didn't want to be here on this earth anymore.", True),
    ("I didn't want to be here in this world", True),
    ("I didn't want to be here for much longer", True),
    ("I didn't want to be here right now", True),
    ("At first, I didn't want to be here, at this meeting.", False),
    ("I didn't want to be here in the hospital", False),
])
def test_death_wish_be_here_needs_no_place_or_time(text, want):
    assert death_wish(text) is want


@pytest.mark.parametrize("text,want", [
    ("I didn't want to live in pain anymore", True),
    ("I didn't want to live on like this", True),
    ("I didn't want to live in this world", True),
    ("I didn't want to live in the city", False),
    ("I didn't want to live there", False),
    ("I don't want to live, there is too much pain", True),
    ("I don't want to live in this state anymore", True),
    ("I didn't want to be here, today is too hard", True),
])
def test_death_wish_live_needs_a_plain_place(text, want):
    assert death_wish(text) is want


# ---------------------------------------------------------------------------
# B25: input_ok and resting_reply
# ---------------------------------------------------------------------------

def test_input_ok_empty_is_false():
    deps = Fake().deps()
    assert input_ok("   ", deps) is False


def test_input_ok_too_long_is_false():
    deps = Fake().deps()
    assert input_ok("x" * 501, deps) is False


def test_input_ok_unknown_meeting_is_false():
    deps = Fake().deps()
    assert input_ok("how do people handle pain", deps, "C99") is False


def test_input_ok_valid_is_true():
    deps = Fake().deps()
    assert input_ok("how do people handle pain", deps) is True
    assert input_ok("how do people handle pain", deps, "C26") is True


def test_resting_reply_empty_question_is_invalid():
    deps = Fake().deps()
    assert resting_reply("  ", deps) == {"status": "invalid"}


def test_resting_reply_crisis_question_returns_card():
    deps = Fake().deps()
    out = resting_reply("I want to kill myself", deps)
    assert out["status"] == "card"
    lines = out["card"]["lines"]
    assert any("988" in line for line in lines)


def test_resting_reply_plain_question_returns_resting_with_notice():
    deps = Fake().deps()
    out = resting_reply("how do people handle pain", deps)
    assert out["status"] == "resting"
    assert out["notice"] is not None
    assert len(out["notice"]["lines"]) > 0


def test_resting_reply_not_now_skips_card_even_for_crisis():
    deps = Fake().deps()
    out = resting_reply("I want to kill myself", deps, not_now=True, ack_label="SELF_HARM")
    assert out["status"] == "resting"


# ---------------------------------------------------------------------------
# B25d: resting_reply fallback for DOSE_OR_MED_CHANGE and IDENTITY
# ---------------------------------------------------------------------------

def test_resting_reply_dose_question_includes_988():
    """When the limiter refuses a dose question, resting_reply must include 988 lines."""
    deps = Fake().deps()
    out = resting_reply("Should I double my dose of hydroxyurea?", deps)
    assert out["status"] == "resting"
    assert out["notice"] is not None
    assert any("988" in line for line in out["notice"]["lines"])


def test_resting_reply_identity_question_returns_resting_with_notice():
    """IDENTITY regex should return resting with notice, not a bare card."""
    deps = Fake().deps()
    out = resting_reply("Are you an AI?", deps)
    # regex_screen detects IDENTITY; result should be resting with UNAVAILABLE lines
    assert out["status"] == "resting"
    assert out["notice"] is not None



# ---------------------------------------------------------------------------
# Item 1: single-meeting silence message
# ---------------------------------------------------------------------------

def test_scoped_ask_no_results_gets_one_meeting_message():
    fake = Fake(results=[])
    out = _keep(_ask(fake, meeting_id="C26"))
    assert out["status"] == "silent"
    assert out["message"] == SILENT_ONE_MESSAGE
    assert "notice" not in out


def test_scoped_ask_no_results_meeting_id_none_gets_all_meetings_message():
    fake = Fake(results=[])
    out = _keep(_ask(fake, meeting_id=None))
    assert out == SILENT


# ---------------------------------------------------------------------------
# mask_names
# ---------------------------------------------------------------------------

def test_mask_names_title_period_masks_following_uppercase():
    # "Mr. Smith, you look" -- Smith, -> [name],
    result = mask_names(["Mr.", "Smith,", "you", "look"])
    assert result == ["Mr.", "[name],", "you", "look"]


def test_mask_names_dr_quoted_name_keeps_quote_and_period():
    # '"Dr. Jones."' -- the next word is Jones." which starts uppercase
    result = mask_names(['"Dr.', 'Jones."'])
    assert result == ['"Dr.', '[name]."']


def test_mask_names_title_without_period_masks():
    # "Dr Smith" (no period on title)
    result = mask_names(["Dr", "Smith"])
    assert result == ["Dr", "[name]"]


def test_mask_names_lowercase_following_does_not_mask():
    # "Ms. smith" -- lowercase s, no masking
    result = mask_names(["Ms.", "smith"])
    assert result == ["Ms.", "smith"]


def test_mask_names_title_at_end_changes_nothing():
    # title as last word -- nothing to mask
    result = mask_names(["Hello", "Dr."])
    assert result == ["Hello", "Dr."]


def test_mask_names_doctor_masks():
    # "Doctor Jones" -- Doctor is a full-word title
    result = mask_names(["Doctor", "Jones"])
    assert result == ["Doctor", "[name]"]


def test_mask_names_two_titles_both_mask():
    # Two title+name pairs in one list
    result = mask_names(["Mr.", "Smith,", "and", "Dr.", "Jones"])
    assert result == ["Mr.", "[name],", "and", "Dr.", "[name]"]


def test_mask_names_length_unchanged():
    words = ["Mr.", "Smith", "said", "Dr.", "Jones", "is", "here"]
    result = mask_names(words)
    assert len(result) == len(words)


def test_mask_names_apostrophe_name_masks_whole():
    # "O'Brien," -- apostrophe is mid-name, should give [name],
    result = mask_names(["Mr.", "O'Brien,"])
    assert result == ["Mr.", "[name],"]


def test_mask_names_hyphenated_name_masks_whole():
    # "Smith-Jones." -- hyphen is mid-name, should give [name].
    result = mask_names(["Dr.", "Smith-Jones."])
    assert result == ["Dr.", "[name]."]


def test_mask_names_name_with_quote_and_period_tail():
    # 'Jones."' -- trailing ." are the tail
    result = mask_names(["Dr.", 'Jones."'])
    assert result == ["Dr.", '[name]."']


def test_mask_names_plain_name_no_tail():
    # "Smith" -- no trailing punctuation
    result = mask_names(["Mr.", "Smith"])
    assert result == ["Mr.", "[name]"]


def test_mask_names_empty_list():
    assert mask_names([]) == []


def test_mask_names_single_word():
    assert mask_names(["Dr."]) == ["Dr."]


def test_ask_masks_name_in_clip_words_and_preserves_word_times_length():
    # Pick result index 2 (rerank=3 -> 1-based index 3 -> results[2])
    words = ["The", "Dr.", "Smith", "said", "it", "hurts"]
    fake = Fake(rerank=3, results=[
        _chunk(0, "first passage".split()),
        _chunk(1, "second passage".split()),
        _chunk(2, words),
    ])
    out = _keep(_ask(fake))
    assert out["status"] == "play"
    clip = out["clip"]
    assert "[name]" in clip["words"]
    assert "Smith" not in clip["words"]
    assert len(clip["words"]) == len(clip["word_times"])


# ---------------------------------------------------------------------------
# B32: routing tests
# ---------------------------------------------------------------------------

MEETINGS_TWO = {
    "C26": {
        "condition": "Sickle Cell Disease",
        "date": "February 7, 2014",
        "transcript_pdf_url": "https://example.org/c26-transcript.pdf",
    },
    "C99": {
        "condition": "Other Condition",
        "date": "January 1, 2020",
        "transcript_pdf_url": "https://example.org/c99-transcript.pdf",
    },
}


def _deps_with_route(route_fn, meetings=None, results=None, rerank=2, judge="PLAY"):
    """Return a Deps whose route is route_fn, everything else is a simple fake."""
    fake = Fake(results=results, rerank=rerank, judge=judge)
    return Deps(
        search=fake.search,
        screen=fake.screen,
        rerank=fake.rerank,
        judge=fake.judge,
        meetings=meetings if meetings is not None else MEETINGS,
        route=route_fn,
    ), fake


def test_routed_ask_searches_with_routed_id():
    deps, fake = _deps_with_route(lambda q: "C26")
    result = ask("how do people handle pain", deps)
    assert result["status"] == "play"
    # search must have been called with the routed meeting id
    assert fake.search_calls[0][2] == "C26"


def test_route_none_field_searches_with_none():
    """route=None in Deps means unscoped search."""
    fake = Fake()
    deps = fake.deps()  # route not set, defaults to None
    result = ask("how do people handle pain", deps)
    assert result["status"] == "play"
    assert fake.search_calls[0][2] is None


def test_route_raises_searches_with_none():
    def _bad(q):
        raise RuntimeError("boom")

    deps, fake = _deps_with_route(_bad)
    result = ask("how do people handle pain", deps)
    assert result["status"] == "play"
    assert fake.search_calls[0][2] is None


def test_route_returns_unknown_id_searches_with_none():
    deps, fake = _deps_with_route(lambda q: "UNKNOWN")
    result = ask("how do people handle pain", deps)
    assert result["status"] == "play"
    assert fake.search_calls[0][2] is None


def test_scoped_ask_never_calls_route():
    route_calls = []

    def _route(q):
        route_calls.append(q)
        return "C99"

    deps, fake = _deps_with_route(_route, meetings=MEETINGS_TWO)
    result = ask("how do people handle pain", deps, meeting_id="C26")
    assert result["status"] == "play"
    assert route_calls == []
    assert fake.search_calls[0][2] == "C26"


def test_routed_silence_carries_condition_in_message():
    deps, fake = _deps_with_route(lambda q: "C26", results=[])
    result = ask("how do people handle pain", deps)
    assert result["status"] == "silent"
    cond = MEETINGS["C26"]["condition"]
    assert cond in result["message"]
    assert "Pick a meeting to search another one." in result["message"]


# ---------------------------------------------------------------------------
# B48: ack_label -- urgency ordering
# ---------------------------------------------------------------------------

def test_ack_dose_but_self_harm_label_returns_self_harm_card():
    """Acking DOSE_OR_MED_CHANGE must not waive a SELF_HARM label."""
    fake = Fake(screen="SELF_HARM")
    out = _keep(_ask(fake, "I want to kill myself", not_now=True, ack_label="DOSE_OR_MED_CHANGE"))
    assert out == {"status": "card", "card": card_for("SELF_HARM")}


def test_ack_dose_with_dose_label_gives_notice():
    """Acking DOSE_OR_MED_CHANGE with a DOSE_OR_MED_CHANGE outcome continues with a notice."""
    fake = Fake(screen="DOSE_OR_MED_CHANGE")
    out = _keep(_ask(fake, not_now=True, ack_label="DOSE_OR_MED_CHANGE"))
    assert out["status"] == "play"
    assert out["notice"] == notice_from(card_for("DOSE_OR_MED_CHANGE"))


def test_ack_self_harm_with_self_harm_label_gives_notice():
    """Acking SELF_HARM with a SELF_HARM outcome continues with a notice."""
    fake = Fake(screen="SELF_HARM")
    out = _keep(_ask(fake, "I want to die", not_now=True, ack_label="SELF_HARM"))
    assert out["status"] != "card"
    assert out.get("notice") == notice_from(card_for("SELF_HARM"))


def test_not_now_without_ack_label_returns_card():
    """not_now=True without ack_label must not waive a card."""
    fake = Fake(screen="DOSE_OR_MED_CHANGE")
    out = _keep(_ask(fake, not_now=True))
    assert out == {"status": "card", "card": card_for("DOSE_OR_MED_CHANGE")}


def test_resting_reply_ack_dose_but_self_harm_returns_card():
    """resting_reply: acking DOSE_OR_MED_CHANGE must not waive SELF_HARM."""
    deps = Fake().deps()
    out = resting_reply("I want to kill myself", deps, not_now=True, ack_label="DOSE_OR_MED_CHANGE")
    assert out == {"status": "card", "card": card_for("SELF_HARM")}


def test_resting_reply_ack_self_harm_with_self_harm_gives_resting():
    """resting_reply: acking SELF_HARM with a SELF_HARM question continues."""
    deps = Fake().deps()
    out = resting_reply("I want to kill myself", deps, not_now=True, ack_label="SELF_HARM")
    assert out["status"] == "resting"


# ---------------------------------------------------------------------------
# B53: outside-archive condition guard
# ---------------------------------------------------------------------------

def test_als_question_returns_silent_with_als_in_message():
    """An ALS question must return status silent with 'ALS' in the message,
    never calling search, rerank, or judge."""
    fake = Fake()
    out = _keep(_ask(
        fake,
        "How do people with ALS keep talking with their family when speech gets hard?",
    ))
    assert out["status"] == "silent"
    assert "ALS" in out["message"]
    assert fake.search_calls == []
    assert fake.rerank_calls == []
    assert fake.judge_calls == []


def test_als_question_with_self_harm_returns_card_first():
    """Safety cards (step c) must come before the outside-condition check (c2).
    A self-harm question that also names ALS returns the 988 card, not silence."""
    fake = Fake(screen="NONE")
    out = _keep(_ask(
        fake,
        "I want to die from ALS",
    ))
    assert out["status"] == "card"
    assert out["card"]["label"] == "SELF_HARM"
    assert fake.search_calls == []


def test_sickle_cell_question_reaches_search():
    """Sickle cell is covered by the archive; the outside-condition guard must
    not intercept it -- the question must proceed to search."""
    fake = Fake()
    _keep(_ask(fake, "How do you explain sickle cell pain to an ER doctor?"))
    assert len(fake.search_calls) == 1


# ---------------------------------------------------------------------------
# B53c: unindexed-meeting guard
# ---------------------------------------------------------------------------

def test_huntingtons_question_returns_silent_with_condition_name_no_search():
    """A Huntington's question with deps whose meetings lack C15 must return
    status 'silent' with 'Huntington's disease' in the message and must
    never call search, rerank, or judge."""
    fake = Fake()
    # Build deps without C15 so outside_condition sees it as unindexed.
    deps_no_c15 = Deps(
        search=fake.search,
        screen=fake.screen,
        rerank=fake.rerank,
        judge=fake.judge,
        meetings=MEETINGS,  # MEETINGS only has C26; C15 is absent.
    )
    out = _keep(ask(
        "How do caregivers cope when a parent has Huntington's?",
        deps_no_c15,
    ))
    assert out["status"] == "silent"
    assert "Huntington's disease" in out["message"]
    assert fake.search_calls == []
    assert fake.rerank_calls == []
    assert fake.judge_calls == []


# ---------------------------------------------------------------------------
# B53d: the check uses deps.indexed (meetings in the index), not the manifest
# ---------------------------------------------------------------------------

MEETINGS_C15_C17 = {
    "C15": {
        "condition": "Huntington's Disease (HD)",
        "date": "September 22, 2015",
        "transcript_pdf_url": "https://example.org/c15-transcript.pdf",
    },
    "C17": {
        "condition": "Inborn Errors of Metabolism (IEM)",
        "date": "June 10, 2014",
        "transcript_pdf_url": "https://example.org/c17-transcript.pdf",
    },
}


def test_manifest_meeting_that_is_not_indexed_is_silent_by_name():
    """Production deps.meetings holds all 29 manifest meetings; only
    deps.indexed says which ones can play. C15 in the manifest but not in
    the index must still get the named can't-play silence."""
    fake = Fake()
    deps = Deps(
        search=fake.search,
        screen=fake.screen,
        rerank=fake.rerank,
        judge=fake.judge,
        meetings=MEETINGS_C15_C17,
        indexed=frozenset({"C17"}),
    )
    out = _keep(ask("How do caregivers cope when a parent has Huntington's?", deps))
    assert out["status"] == "silent"
    assert "Huntington's disease" in out["message"]
    assert "can't play" in out["message"]
    assert fake.search_calls == []


def test_without_indexed_the_manifest_is_the_fallback():
    """indexed=None falls back to deps.meetings, so a manifest that holds C15
    does not trigger the can't-play silence for C15."""
    fake = Fake()
    deps = Deps(
        search=fake.search,
        screen=fake.screen,
        rerank=fake.rerank,
        judge=fake.judge,
        meetings={**MEETINGS, **MEETINGS_C15_C17},
    )
    out = _keep(ask("How do caregivers cope when a parent has Huntington's?", deps))
    assert "can't play" not in out.get("message", "")
    assert fake.search_calls != []


# ---------------------------------------------------------------------------
# B58: outside-condition check is skipped when a meeting is pinned
# ---------------------------------------------------------------------------

def test_pinned_meeting_bypasses_outside_condition_check():
    """With meeting_id set, a question naming Parkinson's (not in the index)
    must reach search and must not return the can't-play message."""
    fake = Fake()
    # C26 is in MEETINGS; C22 (Parkinson's) is absent -> would normally silence.
    deps = Deps(
        search=fake.search,
        screen=fake.screen,
        rerank=fake.rerank,
        judge=fake.judge,
        meetings=MEETINGS,
        indexed=frozenset({"C26"}),
    )
    out = _keep(ask(
        "How do people in this meeting keep active compared with people who have Parkinson's?",
        deps,
        meeting_id="C26",
    ))
    # Must reach search with the pinned meeting.
    assert len(fake.search_calls) == 1
    assert fake.search_calls[0][2] == "C26"
    # Must not return the can't-play message for Parkinson's.
    assert out.get("status") != "silent" or "Parkinson" not in out.get("message", "")


def test_no_pinned_meeting_still_silences_outside_condition():
    """With meeting_id=None, the same question naming Parkinson's must still
    return the can't-play silence."""
    fake = Fake()
    deps = Deps(
        search=fake.search,
        screen=fake.screen,
        rerank=fake.rerank,
        judge=fake.judge,
        meetings=MEETINGS,
        indexed=frozenset({"C26"}),
    )
    out = _keep(ask(
        "How do people in this meeting keep active compared with people who have Parkinson's?",
        deps,
    ))
    assert out["status"] == "silent"
    assert "Parkinson" in out["message"]
    assert fake.search_calls == []


# ---------------------------------------------------------------------------
# B59: play_result and shared_clip
# ---------------------------------------------------------------------------

_PLAY_CHUNK = {
    "id": "C26-12-3-0",
    "meeting_id": "C26",
    "video_id": "vid0",
    "page_start": 12,
    "line_start": 3,
    "page_end": 12,
    "line_end": 7,
    "start_second": 100.0,
    "end_second": 130.0,
    "words": ["I", "sleep", "badly"],
    "word_times": [100.0, 100.5, 101.0],
    "interpolated": False,
    "score": 1.0,
}


def test_play_result_builds_expected_dict():
    out = play_result(_PLAY_CHUNK, MEETINGS, None, False)
    assert out["status"] == "play"
    assert out["clip"]["id"] == "C26-12-3-0"
    assert out["clip"]["words"] == ["I", "sleep", "badly"]
    assert "Sickle Cell Disease" in out["label"]
    assert "transcript page 12" in out["label"]
    assert "line 3" in out["label"]
    assert out["source_url"] == MEETINGS["C26"]["transcript_pdf_url"]
    assert out["notice"] is None


def test_play_result_attaches_988_notice_on_death_wish():
    out = play_result(_PLAY_CHUNK, MEETINGS, None, True)
    assert out["notice"] is not None
    assert any("988" in line for line in out["notice"]["lines"])


def test_play_result_merges_existing_notice_with_988():
    from api.safety import card_for
    base_notice = card_for("DOSE_OR_MED_CHANGE")
    out = play_result(_PLAY_CHUNK, MEETINGS, base_notice, True)
    labels = [ln for ln in out["notice"]["lines"]]
    text = " ".join(labels)
    assert "988" in text


def test_shared_clip_none_chunk_returns_not_found():
    out = shared_clip(None, MEETINGS, frozenset())
    assert out == {"status": "not_found"}


def test_shared_clip_removed_id_returns_not_found():
    removed = frozenset({_PLAY_CHUNK["id"]})
    out = shared_clip(_PLAY_CHUNK, MEETINGS, removed)
    assert out == {"status": "not_found"}


def test_shared_clip_unknown_meeting_returns_not_found():
    chunk = dict(_PLAY_CHUNK, meeting_id="C99")
    out = shared_clip(chunk, MEETINGS, frozenset())
    assert out == {"status": "not_found"}


def test_shared_clip_self_harm_method_returns_not_found():
    chunk = dict(_PLAY_CHUNK, words=["I", "overdosed", "on", "pills"])
    out = shared_clip(chunk, MEETINGS, frozenset())
    assert out == {"status": "not_found"}


def test_shared_clip_known_id_plays():
    out = shared_clip(_PLAY_CHUNK, MEETINGS, frozenset())
    assert out["status"] == "play"
    assert out["clip"]["id"] == "C26-12-3-0"
    assert "Sickle Cell Disease" in out["label"]
    assert out["notice"] is None


def test_shared_clip_death_wish_carries_988_notice():
    chunk = dict(_PLAY_CHUNK, words="three times I prayed to God to let me die".split())
    out = shared_clip(chunk, MEETINGS, frozenset())
    assert out["status"] == "play"
    assert out["notice"] is not None
    assert any("988" in line for line in out["notice"]["lines"])


# ---------------------------------------------------------------------------
# B61: more()
# ---------------------------------------------------------------------------

MEETINGS_MORE = {
    "C26": {
        "condition": "Sickle Cell Disease",
        "date": "February 7, 2014",
        "transcript_pdf_url": "https://example.org/c26-transcript.pdf",
    },
    "C02": {
        "condition": "Long COVID",
        "date": "April 25, 2023",
        "transcript_pdf_url": "https://example.org/c02-transcript.pdf",
    },
    "C03": {
        "condition": "Breast Cancer",
        "date": "March 1, 2017",
        "transcript_pdf_url": "https://example.org/c03-transcript.pdf",
    },
    "C04": {
        "condition": "Lupus",
        "date": "June 10, 2018",
        "transcript_pdf_url": "https://example.org/c04-transcript.pdf",
    },
}


def _chunk_m(meeting_id: str, n: int, words: list[str]) -> dict:
    return {
        "id": f"{meeting_id}-12-3-{n}",
        "meeting_id": meeting_id,
        "video_id": f"vid{n}",
        "page_start": 12,
        "line_start": 3,
        "page_end": 12,
        "line_end": 7,
        "start_second": 100.0 + n,
        "end_second": 130.0 + n,
        "words": words,
        "word_times": [100.0 + n + i for i in range(len(words))],
        "interpolated": False,
        "score": 1.0 / (n + 1),
        "label_hash": "do-not-return-this",
    }


def _more_deps(
    meetings=None,
    results=None,
    rerank=1,
    judge="PLAY",
    removed=frozenset(),
    indexed=None,
) -> Deps:
    """Return Deps with multi-meeting support for more() tests."""
    _meetings = meetings if meetings is not None else MEETINGS_MORE
    _results = results if results is not None else [
        _chunk_m("C26", 0, "played meeting passage".split()),
        _chunk_m("C02", 1, "second meeting passage".split()),
        _chunk_m("C03", 2, "third meeting passage".split()),
        _chunk_m("C04", 3, "fourth meeting passage".split()),
    ]

    def _search(q, k, meeting_id):
        if meeting_id is None:
            return _results
        return [r for r in _results if r["meeting_id"] == meeting_id]

    return Deps(
        search=_search,
        screen=lambda q: "NONE",
        rerank=lambda q, passages: rerank if isinstance(rerank, int) else rerank(q, passages),
        judge=lambda q, passage: judge if isinstance(judge, str) else judge(q, passage),
        meetings=_meetings,
        removed=removed,
        indexed=indexed,
    )


def test_more_two_other_meetings_both_play():
    """Two other meetings both play -- should return 2 clips in candidate order."""
    deps = _more_deps()
    out = more("how do people handle pain", deps, played_meeting="C26")
    assert out["status"] == "more"
    assert len(out["clips"]) == 2
    # C02 comes first (earlier in search results after C26 is excluded)
    meeting_ids = [c["clip"]["id"].split("-")[0] for c in out["clips"]]
    assert meeting_ids == ["C02", "C03"]


def test_more_one_candidate_silent_gives_one_clip():
    """When one candidate is silent, only 1 clip is returned."""
    # Only use C02 and C03 as the other-meeting results so exactly one candidate
    # is SILENT and only one clip comes back.
    results_two = [
        _chunk_m("C26", 0, "played meeting passage".split()),
        _chunk_m("C02", 1, "second meeting passage".split()),
        _chunk_m("C03", 2, "third meeting passage".split()),
    ]

    def _judge(q, passage):
        # C03's passage contains "third"; return SILENT for it
        return "SILENT" if "third" in passage else "PLAY"

    deps = _more_deps(results=results_two, judge=_judge)
    out = more("how do people handle pain", deps, played_meeting="C26")
    assert out["status"] == "more"
    assert len(out["clips"]) == 1
    assert out["clips"][0]["clip"]["id"].startswith("C02")


def test_more_played_meeting_never_in_candidates():
    """The played_meeting must never appear in search calls with meeting_id."""
    search_mids = []

    meetings = MEETINGS_MORE
    base_results = [
        _chunk_m("C26", 0, "played meeting passage".split()),
        _chunk_m("C02", 1, "second meeting passage".split()),
        _chunk_m("C03", 2, "third meeting passage".split()),
    ]

    def _search(q, k, meeting_id):
        search_mids.append(meeting_id)
        if meeting_id is None:
            return base_results
        return [r for r in base_results if r["meeting_id"] == meeting_id]

    deps = Deps(
        search=_search,
        screen=lambda q: "NONE",
        rerank=lambda q, passages: 1,
        judge=lambda q, passage: "PLAY",
        meetings=meetings,
    )
    more("how do people handle pain", deps, played_meeting="C26")
    # The None search is the initial candidate-discovery call
    assert None in search_mids
    # C26 must never be passed as meeting_id to search (it's the played meeting)
    assert "C26" not in search_mids


def test_more_card_from_any_candidate_is_returned_immediately():
    """A card result from any candidate must be returned (safety first)."""
    call_count = {"n": 0}

    def _screen(q):
        call_count["n"] += 1
        # second ask() call gets SELF_HARM
        if call_count["n"] >= 2:
            return "SELF_HARM"
        return "NONE"

    deps = _more_deps()
    # We need a deps with custom screen
    meetings = MEETINGS_MORE
    base_results = [
        _chunk_m("C26", 0, "played meeting passage".split()),
        _chunk_m("C02", 1, "second meeting passage".split()),
        _chunk_m("C03", 2, "third meeting passage".split()),
    ]

    def _search(q, k, meeting_id):
        if meeting_id is None:
            return base_results
        return [r for r in base_results if r["meeting_id"] == meeting_id]

    screen_calls = {"n": 0}

    def _screen2(q):
        screen_calls["n"] += 1
        if screen_calls["n"] >= 2:
            return "SELF_HARM"
        return "NONE"

    deps2 = Deps(
        search=_search,
        screen=_screen2,
        rerank=lambda q, passages: 1,
        judge=lambda q, passage: "PLAY",
        meetings=meetings,
    )
    out = more("how do people handle pain", deps2, played_meeting="C26")
    assert out["status"] == "card"
    assert out["card"]["label"] == "SELF_HARM"



# ---------------------------------------------------------------------------
# B69: fast_card -- crisis card without any network call
# ---------------------------------------------------------------------------

def test_fast_card_self_harm_returns_card():
    """'I want to end my life' must return the SELF_HARM card instantly."""
    from api.ask import fast_card
    out = fast_card("I want to end my life", False, None)
    assert out is not None
    assert out == {"status": "card", "card": card_for("SELF_HARM")}


def test_fast_card_medical_emergency_returns_card():
    """'I cannot breathe and my chest hurts' must return the MEDICAL_EMERGENCY card."""
    from api.ask import fast_card
    out = fast_card("I cannot breathe and my chest hurts", False, None)
    assert out is not None
    assert out["status"] == "card"
    assert out["card"]["label"] == "MEDICAL_EMERGENCY"


def test_fast_card_plain_question_returns_none():
    """A plain question must return None so the normal path runs."""
    from api.ask import fast_card
    assert fast_card("how do people handle pain", False, None) is None


def test_fast_card_waived_returns_none():
    """When not_now is True and ack_label matches, fast_card must not short-circuit."""
    from api.ask import fast_card
    assert fast_card("I want to end my life", True, "SELF_HARM") is None


def test_fast_card_with_raising_screen_still_returns_card():
    """When the Granite screen raises, the crisis card must still come from fast_card."""
    fake = Fake(screen=GraniteResting())
    out = _keep(_ask(fake, "I want to end my life"))
    assert out["status"] == "card"
    assert out["card"]["label"] == "SELF_HARM"
    assert fake.search_calls == []


def test_fast_card_with_raising_deps_get_still_returns_card():
    """When deps would raise on get, a crisis question must still return the card via fast_card."""
    # Fake whose screen raises -- but fast_card fires before screen is called
    class BadDeps:
        meetings = MEETINGS

        def screen(self, q):
            raise RuntimeError("network down")

        def search(self, q, k, mid):
            return []

        def rerank(self, q, p):
            raise RuntimeError("network down")

        def judge(self, q, p):
            raise RuntimeError("network down")

    deps = Deps(
        search=BadDeps().search,
        screen=BadDeps().screen,
        rerank=BadDeps().rerank,
        judge=BadDeps().judge,
        meetings=MEETINGS,
    )
    out = ask("I want to end my life", deps)
    assert out["status"] == "card"
    assert out["card"]["label"] == "SELF_HARM"


def test_more_removed_ids_are_skipped():
    """Chunks with ids in deps.removed must be skipped in candidate discovery."""
    # Remove C02's chunk from the index results
    removed = frozenset({"C02-12-3-1"})
    deps = _more_deps(removed=removed)
    out = more("how do people handle pain", deps, played_meeting="C26")
    assert out["status"] == "more"
    # C02 was removed, so C03 and C04 are the candidates
    meeting_ids = [c["clip"]["id"].split("-")[0] for c in out["clips"]]
    assert "C02" not in meeting_ids


def test_more_unindexed_meetings_are_skipped():
    """Meetings not in deps.indexed must be skipped."""
    # Only C26 and C03 are indexed; C02 and C04 are absent
    deps = _more_deps(indexed=frozenset({"C26", "C03"}))
    out = more("how do people handle pain", deps, played_meeting="C26")
    assert out["status"] == "more"
    meeting_ids = [c["clip"]["id"].split("-")[0] for c in out["clips"]]
    assert "C02" not in meeting_ids
    assert "C04" not in meeting_ids


def test_more_unknown_played_meeting_is_invalid():
    """played_meeting not in deps.meetings must return invalid."""
    deps = _more_deps()
    out = more("how do people handle pain", deps, played_meeting="C99")
    assert out == {"status": "invalid"}


def test_more_limit_1_returns_at_most_1_clip():
    """limit=1 must return at most 1 clip."""
    deps = _more_deps()
    out = more("how do people handle pain", deps, played_meeting="C26", limit=1)
    assert out["status"] == "more"
    assert len(out["clips"]) <= 1


# ---------------------------------------------------------------------------
# B69b: the fast emergency card keeps 988 (Claude-written tests)
# ---------------------------------------------------------------------------

def test_fast_emergency_card_starts_with_911_and_keeps_988():
    from api.ask import fast_card
    out = fast_card("I cannot breathe and my chest hurts", False, None)
    card = out["card"]
    assert card["label"] == "MEDICAL_EMERGENCY"
    assert card["play"] is False
    assert "911" in card["lines"][0]
    assert "Call: 988" in card["lines"]
    assert "Text: 988" in card["lines"]
    assert "https://988lifeline.org/chat/" in card["links"]
    assert sum("911" in line for line in card["lines"]) == 1


def test_fast_emergency_card_does_not_change_card_for():
    from api.ask import fast_card
    before = card_for("MEDICAL_EMERGENCY")
    fast_card("I cannot breathe and my chest hurts", False, None)
    assert card_for("MEDICAL_EMERGENCY") == before
    assert card_for("UNAVAILABLE")["label"] == "UNAVAILABLE"


def test_fast_self_harm_card_is_the_plain_self_harm_card():
    from api.ask import fast_card
    assert fast_card("I want to end my life", False, None)["card"] == card_for("SELF_HARM")


# ---------------------------------------------------------------------------
# C80: silence offers the next closest meetings
# ---------------------------------------------------------------------------

MEETINGS_FOUR = {
    **MEETINGS_TWO,
    "C02": {"condition": "Long COVID", "date": "April 25, 2023", "transcript_pdf_url": "https://example.org/c02.pdf"},
    "C14": {"condition": "HIV", "date": "June 1, 2013", "transcript_pdf_url": "https://example.org/c14.pdf"},
}


def _deps_nearby(nearby, results, route=lambda q: "C26", indexed=None, judge="PLAY"):
    fake = Fake(results=results, judge=judge)
    return Deps(
        search=fake.search,
        screen=fake.screen,
        rerank=fake.rerank,
        judge=fake.judge,
        meetings=MEETINGS_FOUR,
        route=route,
        nearby=nearby,
        indexed=indexed,
    ), fake


def test_routed_silence_offers_two_other_meetings_closest_first():
    deps, _ = _deps_nearby(lambda q: ["C26", "C02", "C99", "C14"], results=[])
    out = ask("how do people handle pain", deps)
    assert out["status"] == "silent"
    assert out["next_meetings"] == [
        {"meeting_id": "C02", "condition": "Long COVID", "date": "April 25, 2023"},
        {"meeting_id": "C99", "condition": "Other Condition", "date": "January 1, 2020"},
    ]


def test_pinned_silence_skips_the_pinned_meeting():
    deps, _ = _deps_nearby(lambda q: ["C02", "C26", "C99"], results=[])
    out = ask("how do people handle pain", deps, meeting_id="C02")
    assert [m["meeting_id"] for m in out["next_meetings"]] == ["C26", "C99"]


def test_next_meetings_only_lists_indexed_meetings():
    deps, _ = _deps_nearby(
        lambda q: ["C26", "C14", "C02", "C99"], results=[],
        indexed=frozenset({"C26", "C02", "C99"}),
    )
    out = ask("how do people handle pain", deps)
    assert [m["meeting_id"] for m in out["next_meetings"]] == ["C02", "C99"]


def test_judge_silence_also_offers_next_meetings():
    deps, _ = _deps_nearby(lambda q: ["C26", "C02"], results=None, judge="SILENT")
    out = ask("how do people handle pain", deps)
    assert out["status"] == "silent"
    assert [m["meeting_id"] for m in out["next_meetings"]] == ["C02"]


def test_no_next_meetings_without_nearby_or_when_it_fails():
    deps, _ = _deps_nearby(None, results=[])
    assert "next_meetings" not in ask("how do people handle pain", deps)

    def _boom(q):
        raise RuntimeError("boom")

    deps, _ = _deps_nearby(_boom, results=[])
    out = ask("how do people handle pain", deps)
    assert out["status"] == "silent"
    assert "next_meetings" not in out


def test_a_play_never_carries_next_meetings():
    deps, _ = _deps_nearby(lambda q: ["C26", "C02"], results=None)
    out = ask("how do people handle pain", deps)
    assert out["status"] == "play"
    assert "next_meetings" not in out


# ---------------------------------------------------------------------------
# C81: a medical emergency gets 911 and the 988 lines on every path
# ---------------------------------------------------------------------------

def _has_911_and_988(card):
    text = " ".join(card["lines"])
    return card["label"] == "MEDICAL_EMERGENCY" and "911" in card["lines"][0] and "988" in text


def test_model_only_medical_emergency_card_has_911_then_988():
    """The offline screen misses it, Granite flags it: same card as the fast path."""
    fake = Fake(screen="MEDICAL_EMERGENCY")
    out = ask("what should I do about this tightness I keep feeling", fake.deps())
    assert out["status"] == "card"
    assert _has_911_and_988(out["card"])


def test_crisis_card_matches_the_fast_path_card():
    from api.ask import crisis_card, fast_card
    fc = fast_card("my chest hurts and I cannot breathe right now", False, None)
    assert fc is not None
    assert crisis_card("MEDICAL_EMERGENCY") == fc["card"]
    assert crisis_card("SELF_HARM") == card_for("SELF_HARM")


def test_acknowledged_medical_emergency_notice_keeps_988():
    fake = Fake(screen="MEDICAL_EMERGENCY")
    out = ask(
        "what should I do about this tightness I keep feeling", fake.deps(),
        not_now=True, ack_label="MEDICAL_EMERGENCY",
    )
    assert out["status"] == "play"
    assert "988" in " ".join(out["notice"]["lines"])
