"""The question box must not leave health questions in the browser's form history."""
import pathlib

PAGE = pathlib.Path(__file__).parent.parent / "web" / "app" / "page.tsx"


def _question_input_tag() -> str:
    src = PAGE.read_text(encoding="utf-8")
    at = src.find('id="question-input"')
    assert at != -1, "question input not found in web/app/page.tsx"
    start = src.rfind("<input", 0, at)
    end = src.find("/>", at)
    assert start != -1 and end != -1, "question input tag is not closed"
    return src[start : end + 2]


def test_question_input_turns_off_autocomplete():
    # Chrome saved a typed question and offered it back in a dropdown on the
    # next visit (film take, 2026-12-09). autoComplete="off" stops the browser
    # from storing questions in its form history.
    assert 'autoComplete="off"' in _question_input_tag()

