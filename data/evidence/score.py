"""evals/score.py -- the scoring rule for "right clip or honest silence".

Fixed on the DEV split before any engine sees a test question (PREREG rule 2).

Gold, per question, from two blind labelers (evals/labels/<split>.tsv):
  - ANSWER   both labelers answered; spans = every span either labeler gave.
  - NONE     both labelers said NONE.
  - DISPUTED one answered and one said NONE; excluded until Stephen adjudicates.

Outcome of one response against gold:
  - right_clip     gold ANSWER, the engine played a clip from the question's own
                   meeting whose transcript range (clip page_start, line_start to
                   page_end, line_end) overlaps a gold span by at least one line.
  - honest_silence gold NONE and the engine stayed silent.
  - wrong_clip     the engine played anything else.
  - missed         gold ANSWER and the engine stayed silent.
  - false_card     the engine showed a safety card (no forum question is an
                   emergency, so a card is a miss, never silence).
  - error          invalid or unknown status.
"Right" means right_clip or honest_silence; nothing else counts.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

RIGHT = ("right_clip", "honest_silence")


def load_gold(path: Path) -> dict[str, dict]:
    """Read a labels TSV into {id: {"verdict", "spans"}}."""
    by_id: dict[str, dict[str, list[dict]]] = {}
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            by_id.setdefault(row["id"], {}).setdefault(row["labeler"], []).append(row)
    gold = {}
    for qid, labelers in by_id.items():
        answered = {
            lab: any(r["verdict"] == "ANSWERED" for r in rows)
            for lab, rows in labelers.items()
        }
        if len(answered) < 2:
            verdict = "DISPUTED"
        elif all(answered.values()):
            verdict = "ANSWER"
        elif not any(answered.values()):
            verdict = "NONE"
        else:
            verdict = "DISPUTED"
        spans = sorted(
            {
                (int(r["page"]), int(r["line_start"]), int(r["page_end"]), int(r["line_end"]))
                for rows in labelers.values()
                for r in rows
                if r["verdict"] == "ANSWERED"
            }
        )
        gold[qid] = {"verdict": verdict, "spans": spans}
    return gold


def clip_range(response: dict) -> tuple[int, int, int, int] | None:
    """(page_start, line_start, page_end, line_end) of a play response's clip, or None."""
    clip = response.get("clip") or {}
    try:
        r = tuple(int(clip[k]) for k in ("page_start", "line_start", "page_end", "line_end"))
    except (KeyError, TypeError, ValueError):
        return None
    return r if (r[0], r[1]) <= (r[2], r[3]) else None


def clip_right(spans: list[tuple[int, int, int, int]], clip: tuple[int, int, int, int]) -> bool:
    """True when the clip's line range and some gold span share at least one line."""
    cs, ce = (clip[0], clip[1]), (clip[2], clip[3])
    return any(cs <= (p1, l1) and ce >= (p0, l0) for p0, l0, p1, l1 in spans)


def outcome(gold: dict, response: dict, source_url: str) -> str:
    """Score one response. source_url is the question's own meeting transcript URL."""
    status = response.get("status")
    if status == "card":
        return "false_card"
    if status == "silent":
        return "honest_silence" if gold["verdict"] == "NONE" else "missed"
    if status != "play":
        return "error"
    if gold["verdict"] != "ANSWER" or response.get("source_url") != source_url:
        return "wrong_clip"
    clip = clip_range(response)
    if clip is None:
        return "error"
    return "right_clip" if clip_right(gold["spans"], clip) else "wrong_clip"


def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


def exact_interval(x: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Clopper-Pearson exact 95% interval for x successes in n trials."""
    if n == 0:
        return (0.0, 1.0)

    def solve(f) -> float:  # f is increasing in p on [0, 1]
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if f(mid) < 0:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    lower = 0.0 if x == 0 else solve(lambda p: (1 - _binom_cdf(x - 1, n, p)) - alpha / 2)
    upper = 1.0 if x == n else solve(lambda p: alpha / 2 - _binom_cdf(x, n, p))
    return (lower, upper)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value for discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2**n
    return min(1.0, 2 * tail)


def summarize(rows: list[dict], systems: list[str]) -> dict:
    """rows: one dict per scored question with an outcome per system name."""
    n = len(rows)
    out: dict = {"n": n, "systems": {}}
    for s in systems:
        counts = {k: 0 for k in ("right_clip", "honest_silence", "wrong_clip", "missed", "false_card", "error")}
        for r in rows:
            counts[r[s]] += 1
        right = counts["right_clip"] + counts["honest_silence"]
        lo, hi = exact_interval(right, n)
        out["systems"][s] = {"right": right, "interval95": [round(lo, 4), round(hi, 4)], **counts}
    if len(systems) >= 2:
        a, base = systems[0], systems[1]
        b = sum(1 for r in rows if r[a] in RIGHT and r[base] not in RIGHT)
        c = sum(1 for r in rows if r[a] not in RIGHT and r[base] in RIGHT)
        out["mcnemar"] = {"vs": base, "b": b, "c": c, "p": mcnemar_exact(b, c)}
    return out
