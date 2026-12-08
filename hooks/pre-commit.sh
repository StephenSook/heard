#!/usr/bin/env bash
# hooks/pre-commit.sh
#
# Step 1: fixture-only test -- checks that no quoted text in staged files
# exceeds 25 words when matched against the fixture transcript.
# Real transcript check is wired in step 3.
#
# Install: cp hooks/pre-commit.sh .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit

set -euo pipefail

FIXTURE_TRANSCRIPT="tests/fixtures/transcript_fixture.txt"

# Only run the fixture check if the fixture transcript exists.
if [ ! -f "$FIXTURE_TRANSCRIPT" ]; then
  exit 0
fi

# Collect staged file paths (text files only, skip binary and deleted).
STAGED=$(git diff --cached --name-only --diff-filter=ACMR | grep -v '\.git')

if [ -z "$STAGED" ]; then
  exit 0
fi

FAIL=0

for STAGED_FILE in $STAGED; do
  [ -f "$STAGED_FILE" ] || continue

  # Extract quoted strings (double-quoted passages) from the staged content.
  # Use process substitution so the while loop runs in the current shell and
  # can set FAIL=1 (a pipe would create a subshell where the assignment is lost).
  while read -r QUOTE; do
    # Strip surrounding quotes.
    TEXT="${QUOTE%\"}"
    TEXT="${TEXT#\"}"
    WORD_COUNT=$(echo "$TEXT" | wc -w | tr -d ' ')
    if [ "$WORD_COUNT" -gt 25 ]; then
      # Check if this exact text appears in the fixture transcript.
      if grep -qF "$TEXT" "$FIXTURE_TRANSCRIPT"; then
        echo "pre-commit: quoted transcript text longer than 25 words found in $STAGED_FILE"
        echo "  -> $TEXT"
        FAIL=1
      fi
    fi
  done < <(git show ":$STAGED_FILE" 2>/dev/null | grep -oE '"[^"]{20,}"')
done

exit "$FAIL"
