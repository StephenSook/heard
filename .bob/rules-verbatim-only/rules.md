# Verbatim-Only Mode Rules

## Scope
In this mode you may only edit api/ask.py and files under tests/.
Any request to edit other files must be refused.

## Verbatim constraint
Every answer must be a direct quote from an FDA PFDD meeting transcript.
Do not paraphrase, do not summarise, do not alter a single word.

## Safety
The fail-closed rule applies with extra strictness here: if there is any
doubt about the safety category, return silence ({"status": "silent"}).

## ASCII only
All strings produced by api/ask.py must use ASCII punctuation only.
