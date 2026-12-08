"""Tests for pipeline/get_model.py using a fake opener."""

from __future__ import annotations

import hashlib
import io
import unittest.mock as mock
from pathlib import Path

import pytest

import pipeline.get_model as gm_module
from pipeline.get_model import get_model


def _sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_opener(data_map: dict[str, bytes]):
    """Return a callable that acts like urllib.request.urlopen."""

    class _Resp:
        def __init__(self, body: bytes):
            self._body = body

        def read(self):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    def opener(url: str):
        for key, body in data_map.items():
            if url.endswith(key):
                return _Resp(body)
        raise FileNotFoundError(f"no fake data for {url}")

    return opener


# Synthetic single-file manifest used for all fake-opener tests
_FAKE_REL = "tokenizer.json"
_FAKE_DATA = b"fake-tokenizer-data-" * 50  # 1000 bytes, deterministic
_FAKE_FILES = [
    (_FAKE_REL, len(_FAKE_DATA), _sha256_of(_FAKE_DATA)),
]


# ---------------------------------------------------------------------------
# Test: wrong hash leaves no file
# ---------------------------------------------------------------------------

def test_wrong_hash_leaves_no_file(tmp_path):
    bad_data = b"\xff" * len(_FAKE_DATA)  # correct size, wrong hash

    opener = _make_opener({_FAKE_REL: bad_data})
    with mock.patch.object(gm_module, "FILES", _FAKE_FILES):
        with pytest.raises(ValueError, match="sha256 mismatch"):
            get_model(out_dir=tmp_path, opener=opener)

    dest = tmp_path / _FAKE_REL
    part = dest.with_suffix(dest.suffix + ".part")
    assert not dest.exists(), "dest file must not exist after hash failure"
    assert not part.exists(), ".part file must not exist after hash failure"


# ---------------------------------------------------------------------------
# Test: good file (correct hash) is written and kept
# ---------------------------------------------------------------------------

def test_good_file_is_kept(tmp_path):
    opener = _make_opener({_FAKE_REL: _FAKE_DATA})
    with mock.patch.object(gm_module, "FILES", _FAKE_FILES):
        get_model(out_dir=tmp_path, opener=opener)

    dest = tmp_path / _FAKE_REL
    assert dest.exists()
    assert dest.read_bytes() == _FAKE_DATA


# ---------------------------------------------------------------------------
# Test: present good file is not re-downloaded
# ---------------------------------------------------------------------------

def test_present_good_file_not_redownloaded(tmp_path):
    dest = tmp_path / _FAKE_REL
    dest.write_bytes(_FAKE_DATA)

    call_count = [0]

    def counting_opener(url: str):
        if url.endswith(_FAKE_REL):
            call_count[0] += 1
        raise AssertionError(f"opener should not be called; called for {url}")

    with mock.patch.object(gm_module, "FILES", _FAKE_FILES):
        get_model(out_dir=tmp_path, opener=counting_opener)

    assert call_count[0] == 0, "already-good file must not be re-downloaded"
    assert dest.read_bytes() == _FAKE_DATA
