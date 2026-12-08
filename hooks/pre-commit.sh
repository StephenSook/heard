#!/usr/bin/env bash
# hooks/pre-commit.sh
#
# Two guards:
#   1. Fixture guard (Step 1): blocks quoted passages > 25 words when matched
#      against the fixture transcript text file.
#   2. Transcript guard (Step 3): when data/raw/*.pdf and .venv/bin/python are
#      present, checks all staged text files for 26+ consecutive transcript
#      words (quoted or not) using pipeline.transcript_guard.
#
# Install: cp hooks/pre-commit.sh .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit

set -euo pipefail

FIXTURE_TRANSCRIPT="tests/fixtures/transcript_fixture.txt"

# ---------------------------------------------------------------------------
# Guard 1: fixture check (double-quoted passages, fixture text file)
# ---------------------------------------------------------------------------

if [ -f "$FIXTURE_TRANSCRIPT" ]; then
  STAGED=$(git diff --cached --name-only --diff-filter=ACMR | grep -v '\.git' || true)

  if [ -n "$STAGED" ]; then
    FAIL=0

    for STAGED_FILE in $STAGED; do
      [ -f "$STAGED_FILE" ] || continue

      while read -r QUOTE; do
        TEXT="${QUOTE%\"}"
        TEXT="${TEXT#\"}"
        WORD_COUNT=$(echo "$TEXT" | wc -w | tr -d ' ')
        if [ "$WORD_COUNT" -gt 25 ]; then
          if grep -qF "$TEXT" "$FIXTURE_TRANSCRIPT"; then
            echo "pre-commit: quoted transcript text longer than 25 words found in $STAGED_FILE"
            echo "  -> $TEXT"
            FAIL=1
          fi
        fi
      done < <(git show ":$STAGED_FILE" 2>/dev/null | grep -oE '"[^"]{20,}"')
    done

    if [ "$FAIL" -ne 0 ]; then
      exit 1
    fi
  fi
fi

# ---------------------------------------------------------------------------
# Guard 2: transcript guard (26+ consecutive words, any context)
# ---------------------------------------------------------------------------

PYTHON=".venv/bin/python"
RAW_DIR="data/raw"

if [ -d "$RAW_DIR" ] && compgen -G "$RAW_DIR/*.pdf" > /dev/null 2>&1 && [ -x "$PYTHON" ]; then
  STAGED=$(git diff --cached --name-only --diff-filter=ACMR | grep -v '\.git' || true)

  if [ -n "$STAGED" ]; then
    # Write staged content into a temp directory, preserving relative paths.
    TMPDIR=$(mktemp -d)
    trap 'rm -rf "$TMPDIR"' EXIT

    for STAGED_FILE in $STAGED; do
      DEST="$TMPDIR/$STAGED_FILE"
      mkdir -p "$(dirname "$DEST")"
      git show ":$STAGED_FILE" > "$DEST" 2>/dev/null || true
    done

    # Build list of copied files that actually exist.
    COPIES=()
    for STAGED_FILE in $STAGED; do
      COPY="$TMPDIR/$STAGED_FILE"
      [ -f "$COPY" ] && COPIES+=("$COPY")
    done

    if [ "${#COPIES[@]}" -gt 0 ]; then
      RESULT=0
      "$PYTHON" -m pipeline.transcript_guard \
        --raw-dir "$RAW_DIR" \
        "${COPIES[@]}" || RESULT=$?
      if [ "$RESULT" -ne 0 ]; then
        echo "pre-commit: transcript guard blocked the commit -- see output above"
        exit 1
      fi
    fi
  fi
fi

exit 0
