#!/usr/bin/env bash
set -euo pipefail
# Run from the repo root: bash ios/scripts/sync-data.sh

DEST_SAFETY="ios/HeardKit/Sources/HeardKit/Resources/safety_rules.json"
DEST_LABELS="ios/HeardKit/Tests/HeardKitTests/Resources/regex_labels.json"

cp data/safety_rules.json "$DEST_SAFETY"
echo "Copied data/safety_rules.json -> $DEST_SAFETY"

.venv/bin/python - <<'PYEOF'
import json, sys, importlib.util

# Load tests/vectors.json
with open("tests/vectors.json", encoding="utf-8") as f:
    vectors = json.load(f)

# Import api.safety without going through package __init__ side effects
import api.safety as safety_mod

cases = vectors["cases"]
out = []
for case_ in cases:
    text = case_["text"]
    label = safety_mod.regex_screen(text)
    out.append({"text": text, "label": label})

dest = "ios/HeardKit/Tests/HeardKitTests/Resources/regex_labels.json"
with open(dest, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=True, indent=1)

print(f"Wrote {len(out)} entries -> {dest}")
PYEOF
