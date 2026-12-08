"""pipeline/chunks.py -- cut aligned turns into short playable passages."""

import re


# ---------------------------------------------------------------------------
# Sentence detection
# ---------------------------------------------------------------------------

_TRAILING_CLOSE = str.maketrans("", "", "\"')]\u2019\u201d")


def _sentence_end(word: str) -> bool:
    """Return True when *word* ends a sentence."""
    stripped = word.rstrip("\"')]\u2019\u201d")
    return bool(stripped) and stripped[-1] in ".?!"


# ---------------------------------------------------------------------------
# chunk_turn
# ---------------------------------------------------------------------------

def chunk_turn(
    words: list,
    target: int = 60,
    max_words: int = 90,
    min_words: int = 12,
) -> list:
    """Return half-open word ranges covering the turn with no gaps or overlaps.

    Args:
        words: list of word strings.
        target: preferred chunk size in words.
        max_words: hard maximum per chunk.
        min_words: minimum chunk size; short final chunks are merged.

    Returns:
        List of (start, end) tuples (half-open).
    """
    n = len(words)
    if n == 0:
        return []

    # Short turn: single chunk.
    if n < min_words:
        return [(0, n)]

    # --- split words into sentences ------------------------------------------
    sentences: list = []  # list of list[int] (word indices)
    current: list = []
    for i, w in enumerate(words):
        current.append(i)
        if _sentence_end(w):
            sentences.append(current)
            current = []
    if current:
        sentences.append(current)

    # --- break sentences longer than max_words into pieces -------------------
    pieces: list = []  # list of list[int]
    for sent in sentences:
        if len(sent) <= max_words:
            pieces.append(sent)
        else:
            for start in range(0, len(sent), max_words):
                pieces.append(sent[start: start + max_words])

    # --- pack pieces into chunks ---------------------------------------------
    chunks: list = []  # list of (start, end)
    chunk_start: int = pieces[0][0]
    chunk_end: int = pieces[0][-1] + 1
    chunk_len: int = len(pieces[0])

    for piece in pieces[1:]:
        plen = len(piece)
        if chunk_len >= target or chunk_len + plen > max_words:
            chunks.append((chunk_start, chunk_end))
            chunk_start = piece[0]
            chunk_end = piece[-1] + 1
            chunk_len = plen
        else:
            chunk_end = piece[-1] + 1
            chunk_len += plen

    chunks.append((chunk_start, chunk_end))

    # --- merge tiny final chunk ----------------------------------------------
    if len(chunks) > 1 and (chunks[-1][1] - chunks[-1][0]) < min_words:
        prev_start, prev_end = chunks[-2]
        last_start, last_end = chunks[-1]
        chunks[-2] = (prev_start, last_end)
        chunks.pop()

    return chunks


# ---------------------------------------------------------------------------
# withhold_names
# ---------------------------------------------------------------------------

# Straight and curly apostrophes.
_APOS = "'\u2019"

# Pattern for a name core: starts with A-Z, contains only letters, apostrophes
# (straight or curly), hyphens, and periods.
_NAME_CORE_RE = re.compile(
    r"^[A-Z][A-Za-z\u2019'\-\.]*$"
)

# Sentence-ending: core ends with . ? ! but NOT a single letter followed by
# period (like "J." -- that is an initial, not a sentence end).
_SENT_END_RE = re.compile(r"[.?!]$")
_INITIAL_RE = re.compile(r"^[A-Za-z]\.$")


def _core(word: str) -> str:
    """Strip leading and trailing punctuation from a word."""
    return word.strip(".,;:!?\"'\u2019()[]")


def _is_name_core(c: str) -> bool:
    """Return True when *c* looks like a name token."""
    if not c:
        return False
    # Must start with uppercase A-Z.
    if not ("A" <= c[0] <= "Z"):
        return False
    # Must consist only of letters, apostrophes (straight/curly), hyphens,
    # periods.
    return bool(_NAME_CORE_RE.fullmatch(c))


def _ends_sentence(raw: str) -> bool:
    """Return True when *raw* ends a sentence.

    An initial like 'J.' does NOT end a sentence.
    """
    # Check raw word for trailing sentence punctuation after optional closing
    # brackets/quotes.
    stripped = raw.rstrip("\"')\u2019\u201d]")
    if not stripped:
        return False
    last = stripped[-1]
    if last not in ".?!":
        return False
    # Build the core for the initial check -- strip leading/trailing punct.
    c = _core(raw)
    if not c:
        return False
    # Single letter + period: the RAW (after rstrip of close chars) ends with
    # one letter then period, e.g. "J." -- does not stop replacement.
    # We detect this by checking the stripped token (not the fully-stripped
    # core) for the pattern <single-letter><period>.
    if re.fullmatch(r"[A-Za-z]\.", stripped):
        return False
    return True


# Title words: replaced when they follow a trigger or another replaced word,
# do NOT count toward the 4-word limit, and do NOT end the scan.
_TITLES: set = {
    "dr", "mr", "mrs", "ms", "miss", "prof", "rev", "st", "sr",
    "sister", "father", "captain", "sgt",
}


def _is_title(raw: str) -> bool:
    """Return True when *raw* is an honorific/title word."""
    c = _core(raw).lower()
    return c in _TITLES


# Triggers: (token sequence that must match, case-insensitive core).
# Each entry is a tuple of core strings to match in order.
_TRIGGERS: list = [
    ("my", "name", "is"),
    ("name's",),         # "name's Jane"
    ("i'm",),            # "I'm Jane"  (straight apostrophe)
    ("i\u2019m",),       # "I\u2019m Jane"  (curly apostrophe)
    ("i", "am"),
    ("this", "is"),
]

# Greeting words: a single word whose core lowercased matches one of these
# acts as a one-word trigger, the same as _TRIGGERS entries.
_GREETINGS: frozenset = frozenset({
    "hi", "hello", "hey", "morning", "afternoon", "evening",
})

# Extra stop words for greeting triggers: if the next word's core lowercased
# matches one of these, do NOT replace it and stop scanning.
_GREETING_STOPS: frozenset = frozenset({
    "everyone", "everybody", "all", "there", "again", "folks",
    "my", "i'm", "this", "thank", "thanks", "today", "and", "so",
    "we", "it",
})


def withhold_names(words: list) -> list:
    """Replace name words after self-introduction triggers with '[withheld]'.

    Triggers (case-insensitive, with leading/trailing punctuation stripped):
      'my name is', "name's", "I'm", "I am", "This is".
      Also single greeting words: hi, hello, hey, morning, afternoon, evening.

    After a trigger, replaces each following word (up to 4) whose core starts
    with an uppercase letter A-Z and contains only letters, apostrophes
    (straight or curly), hyphens, and periods.  Stops at the first word that
    does not qualify, at the single word 'I', or after replacing a word that
    ends a sentence (unless it is a single initial like 'J.').

    For greeting triggers an additional stop applies: a word whose core
    lowercased is in _GREETING_STOPS is never replaced and ends the scan.

    Output length always equals input length.
    """
    out = list(words)
    n = len(words)
    i = 0
    while i < n:
        # Try each trigger at position i.
        trigger_len = 0
        is_greeting = False
        for trig in _TRIGGERS:
            tlen = len(trig)
            if i + tlen > n:
                continue
            match = True
            for k, tok in enumerate(trig):
                if _core(out[i + k]).lower() != tok:
                    match = False
                    break
            if match:
                trigger_len = tlen
                break
        # Also check for a greeting word trigger.
        if trigger_len == 0 and _core(out[i]).lower() in _GREETINGS:
            trigger_len = 1
            is_greeting = True
        if trigger_len == 0:
            i += 1
            continue
        # Scan name words after the trigger.
        j = i + trigger_len
        replaced = 0
        while j < n and replaced < 4:
            raw = out[j]
            c = _core(raw)
            # Stop at the word "I" (bare subject, not a name).
            if c == "I":
                break
            c_lo = c.lower()
            # For greeting triggers: stop at greeting-stop words.
            if is_greeting and c_lo in _GREETING_STOPS:
                break
            # Stop if this word is itself a trigger token (e.g. "I'm").
            is_trigger_token = any(
                len(trig) == 1 and c_lo == trig[0] for trig in _TRIGGERS
            )
            if is_trigger_token:
                break
            # Title word: replace it, do NOT count toward limit, do NOT end scan.
            if _is_title(raw):
                out[j] = "[withheld]"
                j += 1
                continue
            if not _is_name_core(c):
                break
            out[j] = "[withheld]"
            replaced += 1
            ends = _ends_sentence(raw)
            j += 1
            if ends:
                break
        i = j if replaced > 0 else i + 1
    return out


# ---------------------------------------------------------------------------
# chunks_for_record
# ---------------------------------------------------------------------------

WITHHELD = "[withheld]"
MIN_CHUNK_WORDS = 12


# Lowercase particles inside a name ("Ana de la Cruz"); they count only when a
# capitalized name word follows them.
_NAME_PARTICLES = frozenset({
    "de", "da", "del", "della", "di", "du", "la", "le", "van", "von", "der",
    "den", "ter", "bin", "ibn", "al", "el", "dos", "das", "los", "las", "des",
})


def _name_mask(withheld: list) -> list:
    """Mark the name words of the whole record.

    Marks each "[withheld]" word, then after each run of them the next words
    that are capitalized (not "I", at most 2) or lowercase name particles
    followed by a capitalized word (withhold_names stops after 4 name words and
    at the first lowercase word, so "de la Cruz" can follow a withheld name).
    """
    n = len(withheld)
    mask = [w == WITHHELD for w in withheld]
    for i in range(n):
        if withheld[i] != WITHHELD or (i + 1 < n and withheld[i + 1] == WITHHELD):
            continue
        seq: list = []
        caps = 0
        k = i + 1
        while k < n and len(seq) < 5:
            w = withheld[k]
            if w[:1].isupper() and w != "I":
                if caps == 2:
                    break
                caps += 1
            elif _core(w).lower() not in _NAME_PARTICLES:
                break
            seq.append(k)
            k += 1
        while seq and not withheld[seq[-1]][:1].isupper():
            seq.pop()
        for k in seq:
            mask[k] = True
    return mask


def _after_introduction(mask: list, a: int, b: int) -> int | None:
    """Return where a clip over [a, b) may start without playing a name.

    The clip starts after the last name word in the range (see _name_mask),
    which also skips name words carried over from the previous chunk. Returns
    a itself when the range has no name word, and None when nothing follows it.
    """
    last = max((i for i in range(a, b) if mask[i]), default=None)
    if last is None:
        return a
    return last + 1 if last + 1 < b else None


def chunks_for_record(record: dict, words: list, positions: list | None = None) -> list:
    """Cut one offsets record into playable chunk dicts.

    Args:
        record: a dict with keys meeting_id, video_id, start_second,
                end_second, page_start, line_start, page_end, line_end,
                n_words, word_times, interpolated.
        words:  the normalised word list for the turn (len == record["n_words"]).
        positions: optional (page, line) of each word. With it, each chunk
                cites the lines of its own first and last word; without it,
                the record's start and end lines.

    A clip plays only its own words. It starts at the time of its first timed
    word (no lead: the audio before it is the previous sentence or, at a turn
    start, the previous speaker) and ends 0.5 s after its last timed word, but
    never after the next word starts (estimated by position when that word has
    no time) or after the record ends.

    A chunk that holds a name (see _name_mask) starts after it and is dropped
    when fewer than 12 words remain. A clip's end never reaches the next name:
    it stops at that name's first word time, or at the last timed word before
    it when that time is unknown, and the chunk is dropped when there is no
    such word. The chunk id always uses the record's start line and the
    chunk's original first word index.

    Returns:
        List of chunk dicts (may be empty).

    Raises:
        ValueError: if word counts are inconsistent.
    """
    n = record["n_words"]
    if len(words) != n:
        raise ValueError(
            f"len(words)={len(words)} != record['n_words']={n}"
        )
    if len(record["word_times"]) != n:
        raise ValueError(
            f"len(word_times)={len(record['word_times'])} != record['n_words']={n}"
        )
    if positions is not None and len(positions) != n:
        raise ValueError(
            f"len(positions)={len(positions)} != record['n_words']={n}"
        )

    ranges = chunk_turn(words)
    withheld = withhold_names(words)

    meeting_id = record["meeting_id"]
    video_id = record["video_id"]
    page_start = record["page_start"]
    line_start = record["line_start"]

    mask = _name_mask(withheld)
    all_times = record["word_times"]

    result = []
    for a0, b in ranges:
        a = _after_introduction(mask, a0, b)
        if a is None or (a != a0 and b - a < MIN_CHUNK_WORDS):
            continue
        wt_slice = all_times[a:b]
        times = [t for t in wt_slice if t is not None]
        if not times or len(times) < 0.6 * (b - a):
            continue
        start_sec = max(record["start_second"], times[0])
        prev = max((i for i in range(a) if mask[i]), default=None)
        if prev is not None:
            # First known time after the name; times[0] (at or after a) exists.
            start_sec = max(start_sec, next(t for t in all_times[prev + 1:] if t is not None))
        end_sec = min(record["end_second"], times[-1] + 0.5)
        if b < n:
            # Stop where the next word starts, so no unchecked speech plays.
            if all_times[b] is not None:
                end_sec = min(end_sec, all_times[b])
            else:
                j = next((k for k in range(b + 1, n) if all_times[k] is not None), None)
                if j is not None:
                    i_last = a + max(k for k, t in enumerate(wt_slice) if t is not None)
                    est = times[-1] + (all_times[j] - times[-1]) * (b - i_last) / (j - i_last)
                    end_sec = min(end_sec, est)
        nxt = next((j for j in range(b, n) if mask[j]), None)
        if nxt is not None:
            if all_times[nxt] is not None:
                end_sec = min(end_sec, all_times[nxt])
            else:
                known = [t for t in all_times[b:nxt] if t is not None]
                if not known:
                    continue
                end_sec = min(end_sec, known[-1])
        start_sec = round(start_sec, 2)
        end_sec = round(end_sec, 2)
        if end_sec <= start_sec:
            continue
        if positions is not None:
            (p0, l0), (p1, l1) = positions[a], positions[b - 1]
        else:
            p0, l0 = page_start, line_start
            p1, l1 = record["page_end"], record["line_end"]
        result.append(
            {
                "id": f"{meeting_id}-{page_start}-{line_start}-{a0}",
                "meeting_id": meeting_id,
                "video_id": video_id,
                "page_start": p0,
                "line_start": l0,
                "page_end": p1,
                "line_end": l1,
                "start_second": start_sec,
                "end_second": end_sec,
                "words": withheld[a:b],
                "word_times": wt_slice,
                "interpolated": record["interpolated"],
            }
        )
    return result
