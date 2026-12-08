"""pipeline/timing.py -- load per-video whisper.cpp word-timing files.

Word-timing files are JSON produced by whisper.cpp with one word per segment:
  {"transcription": [{"offsets": {"from": <ms>, "to": <ms>}, "text": " word"}, ...]}

The first segment may have empty text; those are skipped.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Word:
    video_id: str
    word: str
    start: float  # seconds within the video
    end: float    # seconds within the video


def whisper_words(path: Path, video_id: str) -> list[Word]:
    """Load words from a whisper.cpp JSON timing file.

    Segments whose text is empty after stripping are skipped.
    """
    data = json.loads(path.read_text())
    words: list[Word] = []
    for seg in data.get("transcription", []):
        text = seg.get("text", "").strip()
        if not text:
            continue
        offsets = seg["offsets"]
        start = offsets["from"] / 1000.0
        end = offsets["to"] / 1000.0
        words.append(Word(video_id=video_id, word=text, start=start, end=end))
    return words


def meeting_words(video_ids: list[str], timing_dir: Path) -> list[Word]:
    """Concatenate words from multiple videos in manifest order.

    Raises FileNotFoundError naming the missing video id if a timing file
    is absent.
    """
    all_words: list[Word] = []
    for vid in video_ids:
        path = timing_dir / f"{vid}.json"
        if not path.exists():
            raise FileNotFoundError(
                f"Word-timing file not found for video id: {vid} (expected {path})"
            )
        all_words.extend(whisper_words(path, vid))
    return all_words


def normalize(token: str) -> str:
    """Lower-case and drop every character that is not a letter or digit."""
    return re.sub(r"[^a-z0-9]", "", token.lower())


def tokens(text: str) -> list[str]:
    """Split text into normalized tokens, dropping tokens that become empty."""
    return [n for n in (normalize(t) for t in text.split()) if n]
