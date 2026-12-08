"""tests/test_chunks.py -- tests for pipeline/chunks.py."""

import pytest
from pipeline.chunks import chunk_turn, withhold_names, chunks_for_record


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _words(n: int, end_mark: str = ".") -> list:
    """Return n words where only the last ends a sentence."""
    words = [f"w{i}" for i in range(n - 1)]
    words.append(f"w{n - 1}{end_mark}")
    return words


def _sentences(counts: list) -> list:
    """Build a word list from a list of sentence lengths."""
    out = []
    for c in counts:
        out.extend(_words(c))
    return out


# ---------------------------------------------------------------------------
# chunk_turn -- item 1 tests
# ---------------------------------------------------------------------------

def test_three_30_word_sentences():
    """3 x 30-word sentences -> [(0, 60), (60, 90)]."""
    words = _sentences([30, 30, 30])
    assert chunk_turn(words) == [(0, 60), (60, 90)]


def test_200_word_no_end_mark():
    """One 200-word sentence with no terminal -> [(0,90),(90,180),(180,200)]."""
    # No end mark: treat as one giant sentence, split by max_words=90.
    words = [f"w{i}" for i in range(200)]
    assert chunk_turn(words) == [(0, 90), (90, 180), (180, 200)]


def test_one_95_word_sentence():
    """One 95-word sentence -> [(0, 95)] (single chunk, no merge needed)."""
    words = _words(95)
    assert chunk_turn(words) == [(0, 95)]


def test_8_word_turn():
    """8-word turn (< min_words=12) -> [(0, 8)]."""
    words = _words(8)
    assert chunk_turn(words) == [(0, 8)]


def test_sentence_ending_in_close_quote():
    """A word ending in '."' counts as a sentence end."""
    # Build first sentence: 29 filler words + 'done."' = 30 words.
    words = [f"w{i}" for i in range(29)] + ['done."']
    # Second and third sentences (30 words each), giving 90 total.
    words.extend(_words(30))
    words.extend(_words(30))
    assert chunk_turn(words) == [(0, 60), (60, 90)]


def test_no_gaps_or_overlaps():
    """Ranges cover the whole turn with no gaps or overlaps."""
    words = _sentences([25, 25, 25, 25])
    ranges = chunk_turn(words)
    # consecutive
    for i in range(len(ranges) - 1):
        assert ranges[i][1] == ranges[i + 1][0]
    assert ranges[0][0] == 0
    assert ranges[-1][1] == len(words)


def test_final_tiny_chunk_merges():
    """A final chunk < min_words is merged into the previous chunk."""
    # 60 words then 5 words: final chunk of 5 should merge into the 60-word chunk.
    words = _sentences([60]) + _words(5)
    ranges = chunk_turn(words)
    assert len(ranges) == 1
    assert ranges[0] == (0, 65)


# ---------------------------------------------------------------------------
# withhold_names -- item 1 tests
# ---------------------------------------------------------------------------

def test_withhold_names_basic():
    """'my name is Jane Roe.' -> '[withheld]' for Jane and Roe."""
    words = ["Hi,", "my", "name", "is", "Jane", "Roe.", "I", "have"]
    result = withhold_names(words)
    assert result == ["Hi,", "my", "name", "is", "[withheld]", "[withheld]", "I", "have"]


def test_withhold_names_lowercase_unchanged():
    """'my name is jane' (lowercase) leaves jane unchanged."""
    words = ["my", "name", "is", "jane"]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "jane"]


def test_withhold_names_length_preserved():
    """Output length always equals input length."""
    for words in [
        ["my", "name", "is", "Alice", "Bob", "extra"],
        ["no", "trigger", "here"],
        [],
    ]:
        assert len(withhold_names(words)) == len(words)


def test_withhold_names_max_four():
    """At most 4 words replaced after 'my name is'."""
    words = ["my", "name", "is", "Alice", "Beth", "Carol", "Dawn", "Eve"]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "[withheld]", "[withheld]", "[withheld]", "[withheld]", "Eve"]


# B14b -- new name-shape tests

def test_withhold_apostrophe_name():
    """'my name is Jane O'Roe and' withholds both name words."""
    words = ["my", "name", "is", "Jane", "O'Roe", "and"]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "[withheld]", "[withheld]", "and"]


def test_withhold_hyphenated_name():
    """'my name is Ann-Marie Doe,' withholds both name words."""
    words = ["my", "name", "is", "Ann-Marie", "Doe,", "here"]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "[withheld]", "[withheld]", "here"]


def test_withhold_mc_name():
    """'my name is Sam McRoe.' withholds both name words."""
    words = ["my", "name", "is", "Sam", "McRoe."]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "[withheld]", "[withheld]"]


def test_withhold_initial_does_not_stop():
    """'my name is J. Roe and' withholds both J. and Roe (initial does not stop)."""
    words = ["my", "name", "is", "J.", "Roe", "and"]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "[withheld]", "[withheld]", "and"]


def test_withhold_im_trigger():
    """'I'm Jane Roe from' withholds Jane and Roe (trigger word itself stays)."""
    words = ["I'm", "Jane", "Roe", "from", "Ohio"]
    result = withhold_names(words)
    assert result == ["I'm", "[withheld]", "[withheld]", "from", "Ohio"]
    assert len(result) == 5


def test_withhold_i_am_trigger():
    """'I am Jane.' withholds Jane."""
    words = ["I", "am", "Jane."]
    result = withhold_names(words)
    assert result == ["I", "am", "[withheld]"]


def test_withhold_this_is_trigger():
    """'This is Jane Roe,' withholds Jane and Roe."""
    words = ["This", "is", "Jane", "Roe,", "speaking"]
    result = withhold_names(words)
    assert result == ["This", "is", "[withheld]", "[withheld]", "speaking"]


def test_withhold_curly_apostrophe_im():
    """Curly-apostrophe I\u2019m Jane withholds Jane."""
    words = ["I\u2019m", "Jane", "here"]
    result = withhold_names(words)
    assert result == ["I\u2019m", "[withheld]", "here"]


def test_withhold_im_from_ohio_unchanged():
    """'I'm from Ohio' -- 'from' is not a name, nothing withheld after trigger."""
    words = ["I'm", "from", "Ohio"]
    result = withhold_names(words)
    assert result == ["I'm", "from", "Ohio"]


def test_withhold_im_number_unchanged():
    """'I'm 38 years' -- '38' is not a name, nothing withheld."""
    words = ["I'm", "38", "years"]
    result = withhold_names(words)
    assert result == ["I'm", "38", "years"]


def test_withhold_im_i_unchanged():
    """'I'm I'm tired' -- the second I'm is a trigger token, not a name."""
    words = ["I'm", "I'm", "tired"]
    result = withhold_names(words)
    assert result == ["I'm", "I'm", "tired"]


def test_withhold_sentence_stops_after_name():
    """'my name is Jane. I have' withholds only Jane (sentence end stops scan)."""
    words = ["my", "name", "is", "Jane.", "I", "have"]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "[withheld]", "I", "have"]


# B14c -- title/honorific tests

def test_withhold_title_dr_does_not_stop():
    """'my name is Dr. Jane Roe and' withholds Dr., Jane and Roe; keeps 'and'."""
    words = ["my", "name", "is", "Dr.", "Jane", "Roe", "and"]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "[withheld]", "[withheld]", "[withheld]", "and"]


def test_withhold_title_mrs():
    """'I'm Mrs. Jane Roe.' withholds all three."""
    words = ["I'm", "Mrs.", "Jane", "Roe."]
    result = withhold_names(words)
    assert result == ["I'm", "[withheld]", "[withheld]", "[withheld]"]


def test_withhold_title_ms_single():
    """'this is Ms. Roe.' withholds both."""
    words = ["this", "is", "Ms.", "Roe."]
    result = withhold_names(words)
    assert result == ["this", "is", "[withheld]", "[withheld]"]


def test_withhold_title_does_not_count_to_limit():
    """'I am Dr. Jane Q. Roe Smith,' withholds title and four name words."""
    words = ["I", "am", "Dr.", "Jane", "Q.", "Roe", "Smith,", "extra"]
    result = withhold_names(words)
    assert result == ["I", "am", "[withheld]", "[withheld]", "[withheld]", "[withheld]", "[withheld]", "extra"]


def test_withhold_jr_suffix_still_works():
    """'my name is Jane Roe Jr. and' withholds three words."""
    words = ["my", "name", "is", "Jane", "Roe", "Jr.", "and"]
    result = withhold_names(words)
    assert result == ["my", "name", "is", "[withheld]", "[withheld]", "[withheld]", "and"]


# B14e -- greeting trigger tests

def test_greeting_hi_period_name_period():
    """'Hi. Jane. If I could' withholds Jane only."""
    words = ["Hi.", "Jane.", "If", "I", "could"]
    result = withhold_names(words)
    assert result == ["Hi.", "[withheld]", "If", "I", "could"]


def test_greeting_good_morning_two_names():
    """'Good morning, Jane Roe, and' withholds both names."""
    # "Good" is not a greeting trigger; "morning," has core "morning" -> trigger
    words = ["Good", "morning,", "Jane", "Roe,", "and"]
    result = withhold_names(words)
    assert result == ["Good", "morning,", "[withheld]", "[withheld]", "and"]


def test_greeting_hello_dr_roe():
    """'Hello Dr. Roe, thanks' withholds Dr. and Roe."""
    words = ["Hello", "Dr.", "Roe,", "thanks"]
    result = withhold_names(words)
    assert result == ["Hello", "[withheld]", "[withheld]", "thanks"]


def test_greeting_hi_everyone_no_withhold():
    """'Hi everyone. I'm Jane' -- everyone stops greeting scan; Jane unchanged."""
    words = ["Hi", "everyone.", "I'm", "Jane"]
    result = withhold_names(words)
    # "everyone" is a greeting stop, so Hi scan stops; then "I'm" triggers normally
    assert result == ["Hi", "everyone.", "I'm", "[withheld]"]


def test_greeting_hi_my_name_is():
    """'Hi, My name is Jane' withholds only Jane (greeting stop at My)."""
    words = ["Hi,", "My", "name", "is", "Jane"]
    result = withhold_names(words)
    # "Hi," core is "Hi" -> greeting trigger; "My" core lowercased is "my" -> stop
    # Then "My name is" is NOT a _TRIGGERS match because "My" != "my" core? No --
    # _TRIGGERS matches core().lower() so "My" -> core "My" -> lower "my" -> matches.
    # So "my name is Jane" at index 1 is also caught -> Jane withheld.
    assert result == ["Hi,", "My", "name", "is", "[withheld]"]


def test_greeting_good_morning_today_unchanged():
    """'Good morning. Today I' is unchanged (Today is a greeting stop after morning)."""
    words = ["Good", "morning.", "Today", "I"]
    result = withhold_names(words)
    assert result == ["Good", "morning.", "Today", "I"]


# ---------------------------------------------------------------------------
# chunks_for_record -- item 2 tests
# ---------------------------------------------------------------------------

def _make_record(n_words: int, times: list, start_second: float = 5.0, end_second: float = 100.0):
    return {
        "meeting_id": "mtg1",
        "video_id": "vid1",
        "page_start": 3,
        "line_start": 10,
        "page_end": 3,
        "line_end": 20,
        "start_second": start_second,
        "end_second": end_second,
        "n_words": n_words,
        "word_times": times,
        "interpolated": False,
        "role": "PATIENT",
    }


def test_chunks_for_record_two_chunks():
    """3 x 30-word sentences -> 2 chunks with correct ids and seconds."""
    words = _sentences([30, 30, 30])
    # times: 10.0, 10.5, 11.0, ... for 90 words
    times = [round(10.0 + i * 0.5, 2) for i in range(90)]
    record = _make_record(90, times, start_second=5.0, end_second=200.0)
    chunks = chunks_for_record(record, words)
    assert len(chunks) == 2

    c0 = chunks[0]
    assert c0["id"] == "mtg1-3-10-0"
    # No lead: audio starts at the first word. The end pad stops where the
    # next word starts (times[59] + 0.5 == times[60] here).
    assert c0["start_second"] == times[0]
    assert c0["end_second"] == round(min(200.0, times[59] + 0.5, times[60]), 2)

    c1 = chunks[1]
    assert c1["id"] == "mtg1-3-10-60"
    assert c1["start_second"] == times[60]
    assert c1["end_second"] == round(min(200.0, times[89] + 0.5), 2)


def test_chunks_start_not_before_record_start():
    """start_second is never earlier than record['start_second']."""
    words = _sentences([30, 30, 30])
    times = [round(0.1 + i * 0.1, 2) for i in range(90)]  # very early times
    record = _make_record(90, times, start_second=50.0, end_second=200.0)
    chunks = chunks_for_record(record, words)
    for chunk in chunks:
        assert chunk["start_second"] >= 50.0


def test_chunks_half_null_skipped():
    """A range whose times are >= 40% null is skipped."""
    words = _sentences([30, 30, 30])
    # First 60 words: all null; last 30 words: valid times
    times = [None] * 60 + [round(100.0 + i * 0.5, 2) for i in range(30)]
    record = _make_record(90, times, start_second=5.0, end_second=200.0)
    chunks = chunks_for_record(record, words)
    # First chunk (0, 60) has 60 nulls -> skipped
    # Second chunk (60, 90) has 30 valid times -> kept
    assert len(chunks) == 1
    assert chunks[0]["id"] == "mtg1-3-10-60"


def test_chunks_mismatched_words_raises():
    """Mismatched len(words) raises ValueError."""
    words = _sentences([30, 30, 30])  # 90 words
    times = [1.0] * 91
    record = _make_record(91, times)
    with pytest.raises(ValueError):
        chunks_for_record(record, words)


def test_chunks_mismatched_word_times_raises():
    """Mismatched len(word_times) raises ValueError."""
    words = _sentences([30, 30, 30])  # 90 words
    record = _make_record(90, [1.0] * 91)  # word_times length 91
    with pytest.raises(ValueError):
        chunks_for_record(record, words)


def test_chunks_name_withheld():
    """A name after 'my name is' is '[withheld]' in chunk words."""
    # Build 90 words: start with "my name is Alice" then filler
    base = ["my", "name", "is", "Alice."] + [f"w{i}." for i in range(26)]
    base += [f"x{i}" for i in range(29)] + ["end."]
    assert len(base) == 60
    base += _words(30)
    assert len(base) == 90
    times = [round(10.0 + i * 0.5, 2) for i in range(90)]
    record = _make_record(90, times)
    chunks = chunks_for_record(record, base)
    c0 = chunks[0]
    # "Alice." (index 3) is withheld, so the clip starts after the introduction,
    # at "w0." (index 4), with no lead before it.
    assert "[withheld]" not in c0["words"]
    assert c0["words"][0] == "w0."
    assert c0["start_second"] == times[4]
    assert c0["id"] == "mtg1-3-10-0"


# ---------------------------------------------------------------------------
# B14g -- line spans per chunk
# ---------------------------------------------------------------------------

def _positions_150() -> list:
    """150 words, 10 per line: page 3 lines 1-13, then page 4 lines 1-2."""
    return [(3, i // 10 + 1) if i < 130 else (4, (i - 130) // 10 + 1) for i in range(150)]


def test_chunks_take_their_own_lines_from_positions():
    words = _sentences([30, 30, 30, 30, 30])
    times = [round(1.0 + i * 0.5, 2) for i in range(150)]
    record = _make_record(150, times, start_second=0.0, end_second=200.0)
    pos = _positions_150()
    chunks = chunks_for_record(record, words, positions=pos)
    assert [c["id"] for c in chunks] == ["mtg1-3-10-0", "mtg1-3-10-60", "mtg1-3-10-120"]
    for (a, b), c in zip(chunk_turn(words), chunks):
        assert (c["page_start"], c["line_start"]) == pos[a]
        assert (c["page_end"], c["line_end"]) == pos[b - 1]
    assert (chunks[1]["page_start"], chunks[1]["line_start"]) > (chunks[0]["page_end"], chunks[0]["line_end"])
    assert (chunks[-1]["page_end"], chunks[-1]["line_end"]) == (4, 2)


def test_chunks_positions_wrong_length_raises():
    words = _sentences([30, 30, 30])
    record = _make_record(90, [1.0] * 90)
    with pytest.raises(ValueError):
        chunks_for_record(record, words, positions=[(1, 1)] * 89)


def test_chunks_without_positions_use_record_lines():
    words = _sentences([30, 30, 30])
    record = _make_record(90, [round(10.0 + i * 0.5, 2) for i in range(90)])
    chunks = chunks_for_record(record, words)
    assert chunks
    for c in chunks:
        assert (c["page_start"], c["line_start"]) == (3, 10)
        assert (c["page_end"], c["line_end"]) == (3, 20)


# ---------------------------------------------------------------------------
# B14g -- a clip starts after a spoken introduction
# ---------------------------------------------------------------------------

def _intro_record(head: list, n_tail: int):
    words = head + [f"t{i}" for i in range(n_tail - 1)] + ["end."]
    times = [round(20.0 + i * 0.5, 2) for i in range(len(words))]
    return words, times, _make_record(len(words), times, start_second=0.0, end_second=500.0)


def test_clip_starts_after_withheld_name_with_no_lead():
    head = "Hi my name is Ann Lee and I have had sickle cell for thirty years".split()
    words, times, record = _intro_record(head, 30)
    c0 = chunks_for_record(record, words)[0]
    assert c0["words"][0] == "and"
    assert "[withheld]" not in c0["words"]
    assert c0["start_second"] == times[head.index("and")]
    assert c0["word_times"][0] == times[head.index("and")]


def test_clip_skips_a_fifth_capitalized_name_word():
    head = "my name is Mary Ann Lou Jo Smith and I have had pain for years".split()
    words, times, record = _intro_record(head, 30)
    c0 = chunks_for_record(record, words)[0]
    assert c0["words"][0] == "and"
    assert "Smith" not in c0["words"]


def test_clip_too_short_after_name_is_dropped():
    words = "Hi my name is Ann Lee and I hurt".split() + ["a"] * 4 + ["end."]
    times = [round(5.0 + i * 0.5, 2) for i in range(len(words))]
    record = _make_record(len(words), times, start_second=0.0, end_second=100.0)
    assert chunks_for_record(record, words) == []


def test_clip_starts_at_its_first_word_even_at_a_turn_start():
    # The record starts 0.7 s before its first word (align.clip_bounds), which
    # is the previous speaker's audio; the clip must not play it.
    words = _sentences([30, 30, 30])
    times = [round(10.0 + i * 0.5, 2) for i in range(90)]
    record = _make_record(90, times, start_second=9.3)
    c0 = chunks_for_record(record, words)[0]
    assert c0["start_second"] == times[0]
    assert c0["words"][0] == "w0"


# ---------------------------------------------------------------------------
# A clip's lead and end pad never reach a name in a neighbouring chunk
# ---------------------------------------------------------------------------

def _two_chunk_record(first: list, second: list, step: float):
    words = first + second
    times = [round(10.0 + i * step, 2) for i in range(len(words))]
    return words, times


def test_clip_lead_never_reaches_back_into_a_name():
    first = [f"p{i}" for i in range(56)] + ["my", "name", "is", "Ann."]
    second = [f"q{i}" for i in range(29)] + ["end."]
    words, times = _two_chunk_record(first, second, 0.3)
    chunks = chunks_for_record(_make_record(90, times, start_second=0.0, end_second=500.0), words)
    assert [c["id"] for c in chunks] == ["mtg1-3-10-60"]
    # The 0.7 s lead would replay "Ann." (word 59); the clip starts at word 60.
    assert chunks[0]["start_second"] == times[60]


def test_clip_skips_name_words_carried_over_from_the_previous_chunk():
    first = [f"p{i}" for i in range(56)] + ["my", "name", "is", "Ann."]
    second = ["Lee", "and"] + [f"q{i}" for i in range(27)] + ["end."]
    words, times = _two_chunk_record(first, second, 0.3)
    chunks = chunks_for_record(_make_record(90, times, start_second=0.0, end_second=500.0), words)
    c = chunks[0]
    assert c["id"] == "mtg1-3-10-60"
    assert c["words"][0] == "and"
    assert "Lee" not in c["words"]
    assert c["start_second"] == times[61]


def _name_after_first_chunk():
    first = [f"p{i}" for i in range(59)] + ["stop."]
    second = ["I", "am", "Ann", "Lee", "and"] + [f"q{i}" for i in range(24)] + ["end."]
    return _two_chunk_record(first, second, 0.1)


def test_clip_pad_stops_where_the_next_name_starts():
    words, times = _name_after_first_chunk()
    chunks = chunks_for_record(_make_record(90, times, start_second=0.0, end_second=500.0), words)
    # The 0.5 s pad after word 59 would reach "Ann" (word 62); the clip ends
    # where the next word (60) starts.
    assert chunks[0]["id"] == "mtg1-3-10-0"
    assert chunks[0]["end_second"] == times[60]


def test_clip_pad_stops_at_last_timed_word_when_name_time_is_unknown():
    words, times = _name_after_first_chunk()
    times[62] = None
    chunks = chunks_for_record(_make_record(90, times, start_second=0.0, end_second=500.0), words)
    assert chunks[0]["id"] == "mtg1-3-10-0"
    assert chunks[0]["end_second"] == times[60]


def test_clip_dropped_when_next_name_cannot_be_bounded():
    words, times = _name_after_first_chunk()
    times[60] = times[61] = times[62] = None
    chunks = chunks_for_record(_make_record(90, times, start_second=0.0, end_second=500.0), words)
    assert [c["id"] for c in chunks] == ["mtg1-3-10-60"]


# ---------------------------------------------------------------------------
# S7: clip audio never plays words outside the clip; name particles
# ---------------------------------------------------------------------------

def test_clip_pad_stops_where_the_next_word_starts():
    first = [f"p{i}" for i in range(59)] + ["stop."]
    second = ["I", "had", "overdosed"] + [f"q{i}" for i in range(26)] + ["end."]
    words, times = _two_chunk_record(first, second, 0.1)
    c0 = chunks_for_record(_make_record(90, times, start_second=0.0, end_second=500.0), words)[0]
    assert c0["id"] == "mtg1-3-10-0"
    assert c0["end_second"] == times[60]


def test_clip_pad_uses_an_estimate_when_the_next_word_has_no_time():
    first = [f"p{i}" for i in range(59)] + ["stop."]
    second = [f"q{i}" for i in range(29)] + ["end."]
    words, times = _two_chunk_record(first, second, 0.1)
    times[60] = None
    c0 = chunks_for_record(_make_record(90, times, start_second=0.0, end_second=500.0), words)[0]
    assert c0["end_second"] == round((times[59] + times[61]) / 2, 2)


def test_clip_skips_a_name_with_lowercase_particles():
    head = "My name is Ana de la Cruz and I have had sickle cell pain for years".split()
    words, times, record = _intro_record(head, 30)
    c0 = chunks_for_record(record, words)[0]
    assert c0["words"][0] == "and"
    assert "Cruz" not in c0["words"]
    assert "de" not in c0["words"][:3]
    assert c0["start_second"] == times[head.index("and")]


def test_trailing_particle_without_a_name_is_kept():
    head = "my name is Ann de and I have had sickle cell pain for many years now".split()
    words, times, record = _intro_record(head, 30)
    c0 = chunks_for_record(record, words)[0]
    assert c0["words"][0] == "de"


@pytest.mark.parametrize("particles", [["de", "los"], ["de", "las"], ["des"]])
def test_name_mask_covers_spanish_and_french_particles(particles):
    from pipeline.chunks import _name_mask
    words = ["My", "name", "is", "[withheld]"] + particles + ["Santos", "and", "I"]
    mask = _name_mask(words)
    assert [w for w, m in zip(words, mask) if m] == ["[withheld]"] + particles + ["Santos"]
