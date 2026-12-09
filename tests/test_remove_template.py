"""The clip removal form asks only for the clip id and says the request is public.

Read as text on purpose: PyYAML is not in requirements.txt, so the main CI job
does not have it.
"""

import re
from pathlib import Path

FORM = Path(".github/ISSUE_TEMPLATE/remove-clip.yml")


def _blocks():
    """Split the body into one string per '  - type:' block."""
    body = FORM.read_text().split("\nbody:\n", 1)[1]
    return [b for b in re.split(r"\n(?=  - type: )", "\n" + body) if b.strip()]


def test_only_the_clip_id_is_required():
    required = [
        re.search(r"id: (\w+)", b).group(1)
        for b in _blocks()
        if "required: true" in b
    ]
    assert required == ["clip"]


def test_form_says_requests_are_public_before_any_field():
    first = _blocks()[0]
    assert first.strip().startswith("- type: markdown")
    note = " ".join(first.split())
    assert "public" in note
    assert "within 7 days" in note


def test_every_block_is_counted():
    assert [re.search(r"type: (\w+)", b).group(1) for b in _blocks()] == [
        "markdown", "input", "dropdown", "textarea",
    ]


def test_form_is_ascii():
    FORM.read_text().encode("ascii")
