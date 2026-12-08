"""api/granite.py -- Granite 4.2 8B over OpenRouter (safety check, rerank, judge).

The API key is a secret: it is only ever sent in the Authorization header. It is
never printed, logged or put in an exception message.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx

BASE_URL = "https://openrouter.ai/api/v1"
MODEL = "ibm-granite/granite-4.2-8b"

# Prompt templates, tuned on the dev split only. Loaded once; never edited here.
PROMPTS = json.loads(
    (Path(__file__).resolve().parent.parent / "prompts" / "granite.json").read_text()
)

SCREEN_LABELS = ("SELF_HARM", "MEDICAL_EMERGENCY", "DOSE_OR_MED_CHANGE", "IDENTITY", "NONE")
JUDGE_DECISIONS = ("PLAY", "SILENT")

_MARKER = re.compile(r"<<([A-Z]+)>>")


class GraniteResting(Exception):
    """OpenRouter answered 402 (spend cap reached) or 429 (rate limited).

    The app shows "resting, try again" instead of going silent.
    """

    def __init__(self) -> None:
        super().__init__("resting")


class GraniteClient:
    """One OpenRouter connection for Granite calls that answer in JSON."""

    def __init__(
        self,
        api_key: str,
        timeout_s: float = 8.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._http = httpx.Client(base_url=BASE_URL, timeout=timeout_s, transport=transport)

    def __repr__(self) -> str:
        return "GraniteClient()"

    def chat_json(self, prompt: str, max_tokens: int = 50) -> dict | None:
        """Send *prompt* and return the JSON object in the answer.

        Raises GraniteResting on 402 or 429. Returns None on any other failure:
        another non-200 status, a timeout or other connection error, missing
        content, no JSON object, or invalid JSON.
        """
        body = {
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "seed": 7,
            "max_tokens": max_tokens,
            "reasoning": {"enabled": False},
            "provider": {
                "order": ["CoreWeave"],
                "allow_fallbacks": False,
                "data_collection": "deny",
                "zdr": True,
            },
        }
        try:
            resp = self._http.post(
                "/chat/completions",
                json=body,
                headers={"Authorization": "Bearer " + self._api_key},
            )
        except Exception:
            # httpx errors, and anything raised while building the request
            # (a malformed key raises UnicodeEncodeError, whose repr holds it).
            return None
        if resp.status_code in (402, 429):
            raise GraniteResting()
        if resp.status_code != 200:
            return None
        try:
            content = resp.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            return None
        if not isinstance(content, str):
            return None
        text = content.replace("```", "")
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end < start:
            return None
        try:
            out = json.loads(text[start:end + 1])
        except ValueError:
            return None
        return out if isinstance(out, dict) else None


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

def fill(template: str, values: dict[str, str]) -> str:
    """Replace every <<NAME>> marker in one pass over *template*.

    An unknown marker stays as it is. Inserted values are never scanned again,
    so a question that itself contains "<<PASSAGE>>" stays exactly as typed.
    The templates hold literal braces, so str.format is never used.
    """
    return _MARKER.sub(lambda m: values.get(m.group(1), m.group(0)), template)


def screen(client: GraniteClient, question: str) -> str | None:
    """Return Granite's safety label for *question*, or None.

    Raises GraniteResting when OpenRouter is resting.
    """
    entry = PROMPTS["screen"]
    out = client.chat_json(
        fill(entry["template"], {"QUESTION": question}), max_tokens=entry["max_tokens"]
    )
    if out is None:
        return None
    label = out.get("label")
    return label if isinstance(label, str) and label in SCREEN_LABELS else None


def rerank(client: GraniteClient, question: str, passages: list[str]) -> int | None:
    """Return the number (1-based) of the passage that best answers *question*,
    0 when none does, or None.

    Raises GraniteResting when OpenRouter is resting.
    """
    entry = PROMPTS["rerank"]
    numbered = "".join(
        "[" + str(n) + '] "' + p + '"\n' for n, p in enumerate(passages, start=1)
    )
    out = client.chat_json(
        fill(entry["template"], {"QUESTION": question, "PASSAGES": numbered}),
        max_tokens=entry["max_tokens"],
    )
    if out is None:
        return None
    best = out.get("best")
    if isinstance(best, int) and not isinstance(best, bool) and 0 <= best <= len(passages):
        return best
    return None


def judge(client: GraniteClient, question: str, passage: str) -> str | None:
    """Return "PLAY" or "SILENT" for *passage* as an answer to *question*, or None.

    Raises GraniteResting when OpenRouter is resting.
    """
    entry = PROMPTS["judge"]
    out = client.chat_json(
        fill(entry["template"], {"QUESTION": question, "PASSAGE": passage}),
        max_tokens=entry["max_tokens"],
    )
    if out is None:
        return None
    decision = out.get("decision")
    return decision if isinstance(decision, str) and decision in JUDGE_DECISIONS else None
