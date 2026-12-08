# Heard -- Project Rules

## ASCII punctuation only
No em dashes (use --), no en dashes, no curly quotes (use straight quotes),
no ellipsis character (use ...). This applies to every file and every
user-facing string.

## Verbatim patient words
Patient and caregiver words are never paraphrased, summarised, or rewritten.
Heard surfaces testimony exactly as spoken.

## No transcript text in git
Never commit transcript text. Only page and line numbers are stored in
data/offsets/. Text is rebuilt at build time from fetched PDFs.

## Fail closed on safety
If the safety screen or LLM safety check is uncertain, return silence.
Never play a clip when the safety outcome is ambiguous.

## Server-side secrets
The OpenRouter API key is server-side only. It must never appear in a browser
bundle, a client-side file, or git history.

## Receipt files are runner-only
Never create, edit or delete files in bob_sessions/receipts/. Receipts are
written exclusively by the headless Bob runner after a run completes.
