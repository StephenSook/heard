"""api/granite.py -- Granite 4.2 8B over OpenRouter (safety check, rerank, judge).

The API key is a secret: it is only ever sent in the Authorization header. It is
never printed, logged or put in an exception message.
"""

from __future__ import annotations

import json

import httpx

BASE_URL = "https://openrouter.ai/api/v1"
MODEL = "ibm-granite/granite-4.2-8b"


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
        except httpx.HTTPError:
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
