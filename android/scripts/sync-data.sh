#!/usr/bin/env bash
# Run from the repo root: bash android/scripts/sync-data.sh
set -euo pipefail

DEST_SAFETY="android/app/src/main/assets/safety_rules.json"
DEST_LABELS="android/app/src/androidTest/assets/regex_labels.json"

cp data/safety_rules.json "$DEST_SAFETY"
echo "Copied data/safety_rules.json -> $DEST_SAFETY"

cp ios/HeardKit/Tests/HeardKitTests/Resources/regex_labels.json "$DEST_LABELS"
echo "Copied ios/HeardKit/Tests/HeardKitTests/Resources/regex_labels.json -> $DEST_LABELS"
