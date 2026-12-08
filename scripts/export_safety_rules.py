"""Export offline safety rules to data/safety_rules.json.

Usage:
    python -m scripts.export_safety_rules          # write the file
    python -m scripts.export_safety_rules --check  # exit 1 if file differs
"""
import argparse
import json
import pathlib
import sys

from api.safety import (
    CATEGORIES,
    _CARDS,
    _PATTERN_MAP,
    card_for,
)

OUT = pathlib.Path("data/safety_rules.json")


def _build() -> str:
    order = [c for c in CATEGORIES if c != "NONE"]

    patterns = {cat: list(_PATTERN_MAP[cat]) for cat in order}

    cards: dict = {}
    for label in order:
        base = _CARDS[label]
        cards[label] = {"lines": list(base["lines"]), "links": list(base["links"])}
    unavailable = card_for("UNAVAILABLE")
    cards["UNAVAILABLE"] = {
        "lines": unavailable["lines"],
        "links": unavailable["links"],
    }

    doc = {
        "version": 1,
        "source": "api/safety.py",
        "normalise": {"lowercase": True, "replace": [["\u2019", "'"]]},
        "order": order,
        "patterns": patterns,
        "cards": cards,
    }
    return json.dumps(doc, indent=2, ensure_ascii=True) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    want = _build()

    if args.check:
        if OUT.exists():
            got = OUT.read_text(encoding="utf-8")
            if got == want:
                sys.exit(0)
            # find first differing line
            want_lines = want.splitlines()
            got_lines = got.splitlines()
            for i, (w, g) in enumerate(zip(want_lines, got_lines), 1):
                if w != g:
                    print(f"{OUT}: line {i} differs")
                    sys.exit(1)
            if len(want_lines) != len(got_lines):
                print(f"{OUT}: line count differs ({len(got_lines)} on disk, {len(want_lines)} expected)")
            sys.exit(1)
        else:
            print(f"{OUT}: file missing")
            sys.exit(1)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(want, encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
