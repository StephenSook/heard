"""pipeline/align.py -- align transcript tokens to whisper word-timing tokens.

Algorithm
---------
1. Find 6-gram anchors: n-grams that occur exactly once in both t_tokens and
   w_tokens.
2. Keep the longest strictly increasing chain (by both t and w index).
3. Inside each gap (between consecutive anchors, and before/after the chain),
   use difflib.SequenceMatcher on the sub-sequences when both sides are under
   4,000 tokens.
4. Merge results, ensuring the final mapping is strictly increasing.
"""
from __future__ import annotations

import bisect
import difflib
from typing import Sequence

from pipeline.timing import Word

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_ANCHOR_N = 6          # n-gram size for anchors
_GAP_LIMIT = 4000      # max gap length on either side for difflib fill


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_ngram_index(seq: list[str], n: int) -> dict[tuple, list[int]]:
    """Return a dict mapping n-gram -> list of start indices."""
    index: dict[tuple, list[int]] = {}
    for i in range(len(seq) - n + 1):
        gram = tuple(seq[i:i + n])
        index.setdefault(gram, []).append(i)
    return index


def _longest_increasing_chain(
    pairs: list[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Return the longest chain of (t_i, w_i) pairs increasing in both dims.

    Uses patience-sort style LIS on w_i after sorting by t_i, with the
    additional constraint that w_i must also increase strictly.
    """
    if not pairs:
        return []
    # Sort by t index (already sorted since we enumerate in order).
    pairs = sorted(pairs, key=lambda p: (p[0], p[1]))

    # LIS on w values (strictly increasing).
    # tails[k] = smallest w tail of increasing subsequence of length k+1.
    tails: list[int] = []
    # For reconstruction.
    prev: list[int] = [-1] * len(pairs)
    indices: list[int] = []  # index of the pair ending each tail

    for idx, (ti, wi) in enumerate(pairs):
        pos = bisect.bisect_left(tails, wi)
        if pos == len(tails):
            tails.append(wi)
            indices.append(idx)
        else:
            tails[pos] = wi
            indices[pos] = idx
        prev[idx] = indices[pos - 1] if pos > 0 else -1

    # Reconstruct.
    chain: list[tuple[int, int]] = []
    k = indices[-1] if tails else -1
    while k != -1:
        chain.append(pairs[k])
        k = prev[k]
    chain.reverse()
    return chain


def _fill_gap(
    t_sub: list[str],
    w_sub: list[str],
    t_offset: int,
    w_offset: int,
    result: list[int | None],
) -> None:
    """Use difflib to fill result[t_offset:t_offset+len(t_sub)] for a gap.

    Only called when both sub-sequences are under _GAP_LIMIT.
    Writes matched w indices (absolute) into result; does not overwrite
    already-set values.
    """
    if not t_sub or not w_sub:
        return
    sm = difflib.SequenceMatcher(None, t_sub, w_sub, autojunk=False)
    for block in sm.get_matching_blocks():
        ai, bi, size = block
        if size == 0:
            continue
        for k in range(size):
            t_idx = t_offset + ai + k
            w_idx = w_offset + bi + k
            if result[t_idx] is None:
                result[t_idx] = w_idx


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def align(t_tokens: list[str], w_tokens: list[str]) -> list[int | None]:
    """For each transcript token, return the index of its matched word or None.

    The result is strictly increasing wherever not None.
    """
    n = len(t_tokens)
    result: list[int | None] = [None] * n

    if not t_tokens or not w_tokens:
        return result

    # Step 1: build anchor index.
    t_idx_map = _build_ngram_index(t_tokens, _ANCHOR_N)
    w_idx_map = _build_ngram_index(w_tokens, _ANCHOR_N)

    # Step 2: find shared unique n-grams.
    unique_pairs: list[tuple[int, int]] = []
    for gram, t_positions in t_idx_map.items():
        if len(t_positions) != 1:
            continue
        w_positions = w_idx_map.get(gram)
        if w_positions is None or len(w_positions) != 1:
            continue
        unique_pairs.append((t_positions[0], w_positions[0]))

    # Step 3: longest increasing chain.
    chain = _longest_increasing_chain(unique_pairs)

    # Step 4: write anchors into result.
    for ti, wi in chain:
        for k in range(_ANCHOR_N):
            if result[ti + k] is None:
                result[ti + k] = wi + k

    # Step 5: fill gaps with difflib.
    # Build the boundary list: gaps are between chain anchor runs.
    # Boundaries: (t_start, t_end, w_start, w_end) of each gap region.
    # Chain gives anchor start positions; each anchor occupies _ANCHOR_N slots.
    if chain:
        # Gap before first anchor.
        t0, w0 = chain[0]
        if t0 > 0 and w0 > 0 and t0 < _GAP_LIMIT and w0 < _GAP_LIMIT:
            _fill_gap(t_tokens[:t0], w_tokens[:w0], 0, 0, result)

        # Gaps between consecutive anchors.
        for i in range(len(chain) - 1):
            t_end_prev = chain[i][0] + _ANCHOR_N   # exclusive end of prev anchor
            w_end_prev = chain[i][1] + _ANCHOR_N
            t_start_next = chain[i + 1][0]
            w_start_next = chain[i + 1][1]
            t_gap = t_start_next - t_end_prev
            w_gap = w_start_next - w_end_prev
            if t_gap > 0 and w_gap > 0 and t_gap < _GAP_LIMIT and w_gap < _GAP_LIMIT:
                _fill_gap(
                    t_tokens[t_end_prev:t_start_next],
                    w_tokens[w_end_prev:w_start_next],
                    t_end_prev,
                    w_end_prev,
                    result,
                )

        # Gap after last anchor.
        t_last_end = chain[-1][0] + _ANCHOR_N
        w_last_end = chain[-1][1] + _ANCHOR_N
        t_tail = n - t_last_end
        w_tail = len(w_tokens) - w_last_end
        if t_tail > 0 and w_tail > 0 and t_tail < _GAP_LIMIT and w_tail < _GAP_LIMIT:
            _fill_gap(
                t_tokens[t_last_end:],
                w_tokens[w_last_end:],
                t_last_end,
                w_last_end,
                result,
            )
    else:
        # No anchors: try full difflib if both fit.
        if n < _GAP_LIMIT and len(w_tokens) < _GAP_LIMIT:
            _fill_gap(t_tokens, w_tokens, 0, 0, result)

    # Step 6: enforce strictly increasing -- clear any violations.
    last_w = -1
    for i in range(n):
        if result[i] is not None:
            if result[i] <= last_w:
                result[i] = None
            else:
                last_w = result[i]

    return result


def coverage(mapping: list[int | None]) -> float:
    """Return the fraction of tokens that are matched."""
    if not mapping:
        return 0.0
    matched = sum(1 for v in mapping if v is not None)
    return matched / len(mapping)


def backward_jumps(
    mapping: list[int | None],
    words: list[Word],
    limit_s: float = 1.0,
) -> int:
    """Count consecutive matched tokens in the same video whose start time
    goes backward by more than limit_s seconds.
    """
    count = 0
    prev_wi: int | None = None
    for wi in mapping:
        if wi is None:
            prev_wi = None
            continue
        if prev_wi is not None:
            w_prev = words[prev_wi]
            w_curr = words[wi]
            if (
                w_curr.video_id == w_prev.video_id
                and w_prev.start - w_curr.start > limit_s
            ):
                count += 1
        prev_wi = wi
    return count


def word_times(
    span: range,
    mapping: list[int | None],
    words: list[Word],
) -> list[float | None]:
    """Return the start time (rounded to 0.01 s) of each token's matched word.

    Returns None for unmatched tokens.
    """
    result: list[float | None] = []
    for i in span:
        wi = mapping[i]
        if wi is None:
            result.append(None)
        else:
            result.append(round(words[wi].start, 2))
    return result


def clip_bounds(
    span: range,
    next_span: range | None,
    mapping: list[int | None],
    words: list[Word],
) -> dict | None:
    """Compute clip boundaries for a speaker turn.

    Returns a dict with keys: video_id, start_s, end_s, interpolated.
    Returns None if the start cannot be determined (turn is dropped).

    Start determination:
    - Look at the first 5 tokens of span; use the first matched one as t.
    - If none of the first 5 are matched, interpolate linearly by token position
      between the nearest matched tokens before and after the span start,
      provided both are in the same video; set interpolated=True.
    - If interpolation is not possible, return None.
    start_s = max(0, t - 0.7)
    The clip's video is the start word's video.

    End determination:
    - If next_span exists and its first matched word is in the same video, use
      that time.
    - Otherwise use the last matched word of this span in the clip's video + 0.5.
    """
    interpolated = False
    start_wi: int | None = None

    # Try to find matched token in first 5.
    first_five = list(span)[:5]
    for idx in first_five:
        if idx < len(mapping) and mapping[idx] is not None:
            start_wi = mapping[idx]
            break

    if start_wi is None:
        # Attempt interpolation.
        span_start = span.start

        # Find nearest matched token before span_start.
        before_i: int | None = None
        before_wi: int | None = None
        for i in range(span_start - 1, -1, -1):
            if mapping[i] is not None:
                before_i = i
                before_wi = mapping[i]
                break

        # Find nearest matched token after span_start (within or beyond span).
        after_i: int | None = None
        after_wi: int | None = None
        for i in range(span_start, len(mapping)):
            if mapping[i] is not None:
                after_i = i
                after_wi = mapping[i]
                break

        if (
            before_i is not None
            and after_i is not None
            and before_wi is not None
            and after_wi is not None
            and words[before_wi].video_id == words[after_wi].video_id
        ):
            # Linear interpolation by token position.
            t_range = after_i - before_i
            t_before = words[before_wi].start
            t_after = words[after_wi].start
            if t_range > 0:
                frac = (span_start - before_i) / t_range
                t = t_before + frac * (t_after - t_before)
                video_id = words[before_wi].video_id
                start_s = max(0.0, t - 0.7)
                interpolated = True

                # Compute end_s.
                end_s = _compute_end(
                    span, next_span, mapping, words, video_id
                )
                if end_s is None:
                    return None

                return {
                    "video_id": video_id,
                    "start_s": round(start_s, 2),
                    "end_s": round(end_s, 2),
                    "interpolated": interpolated,
                }
        return None

    # Normal case: start_wi is set.
    video_id = words[start_wi].video_id
    t = words[start_wi].start
    start_s = max(0.0, t - 0.7)

    end_s = _compute_end(span, next_span, mapping, words, video_id)
    if end_s is None:
        return None

    return {
        "video_id": video_id,
        "start_s": round(start_s, 2),
        "end_s": round(end_s, 2),
        "interpolated": interpolated,
    }


def _compute_end(
    span: range,
    next_span: range | None,
    mapping: list[int | None],
    words: list[Word],
    video_id: str,
) -> float | None:
    """Compute the end time for a clip.

    Priority:
    1. If next_span exists and its first matched word is in the same video,
       use that word's start time.
    2. Otherwise use the last matched word in this span that belongs to video_id,
       plus 0.5 s.
    """
    if next_span is not None:
        for idx in next_span:
            if idx >= len(mapping):
                break
            wi = mapping[idx]
            if wi is not None:
                if words[wi].video_id == video_id:
                    return words[wi].start
                break  # first matched word in next span is in a different video

    # Fall back: last matched word of this span in this video.
    last_t: float | None = None
    for idx in span:
        if idx >= len(mapping):
            break
        wi = mapping[idx]
        if wi is not None and words[wi].video_id == video_id:
            last_t = words[wi].start

    if last_t is not None:
        return last_t + 0.5
    return None


def long_turn_start_found(span: range, mapping: list[int | None]) -> bool:
    """For spans of 50 or more tokens, True when any of the first 5 is matched.

    For shorter spans, always returns True (not applicable).
    """
    if len(span) < 50:
        return True
    first_five = list(span)[:5]
    return any(
        i < len(mapping) and mapping[i] is not None
        for i in first_five
    )
