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

_NAME_RE = re.compile(r"^[A-Z][a-z]+$")


def _strip_punct(word: str) -> str:
    """Strip leading/trailing punctuation for comparison."""
    return word.strip(".,;:!?\"'()[]")


def withhold_names(words: list) -> list:
    """Replace names after 'my name is' with '[withheld]'.

    Scans for the phrase 'my name is' (case-insensitive, punctuation ignored).
    After it, replaces the next 1-4 words that each start with a capital letter
    followed only by lowercase letters (ignoring trailing punctuation) with
    '[withheld]'.  Every other word is unchanged.  Returns a list of the same
    length as the input.
    """
    out = list(words)
    n = len(words)
    i = 0
    while i <= n - 3:
        if (
            _strip_punct(out[i]).lower() == "my"
            and _strip_punct(out[i + 1]).lower() == "name"
            and _strip_punct(out[i + 2]).lower() == "is"
        ):
            j = i + 3
            replaced = 0
            while j < n and replaced < 4:
                core = _strip_punct(out[j])
                if _NAME_RE.fullmatch(core):
                    out[j] = "[withheld]"
                    replaced += 1
                    j += 1
                else:
                    break
            i = j
        else:
            i += 1
    return out


# ---------------------------------------------------------------------------
# chunks_for_record
# ---------------------------------------------------------------------------

def chunks_for_record(record: dict, words: list) -> list:
    """Cut one offsets record into playable chunk dicts.

    Args:
        record: a dict with keys meeting_id, video_id, start_second,
                end_second, page_start, line_start, n_words, word_times,
                interpolated.
        words:  the normalised word list for the turn (len == record["n_words"]).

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

    ranges = chunk_turn(words)
    withheld = withhold_names(words)

    meeting_id = record["meeting_id"]
    video_id = record["video_id"]
    page_start = record["page_start"]
    line_start = record["line_start"]

    result = []
    for a, b in ranges:
        wt_slice = record["word_times"][a:b]
        times = [t for t in wt_slice if t is not None]
        if len(times) < 0.6 * (b - a):
            continue
        start_sec = round(max(record["start_second"], times[0] - 0.7), 2)
        end_sec = round(min(record["end_second"], times[-1] + 0.5), 2)
        result.append(
            {
                "id": f"{meeting_id}-{page_start}-{line_start}-{a}",
                "meeting_id": meeting_id,
                "video_id": video_id,
                "page_start": page_start,
                "line_start": line_start,
                "start_second": start_sec,
                "end_second": end_sec,
                "words": withheld[a:b],
                "word_times": wt_slice,
                "interpolated": record["interpolated"],
            }
        )
    return result
