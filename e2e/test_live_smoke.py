"""e2e/test_live_smoke.py -- a real browser walks the judge's path on the live site.

Run:  pip install -r e2e/requirements.txt && python -m playwright install chromium
      pytest e2e            (BASE_URL defaults to https://heard-voices.vercel.app)

Outside testpaths on purpose: it needs a browser and the network, and it spends a few
cents of model credit per run (two Granite answers). The crisis checks use the offline
screen and spend nothing. Each test is what the /judge page tells a judge to try.
"""
from __future__ import annotations

import os
import re
from urllib.parse import quote

import pytest
from playwright.sync_api import Page, expect

BASE = os.environ.get("BASE_URL", "https://heard-voices.vercel.app").rstrip("/")
ANSWER_WAIT_MS = 35_000  # the page itself gives up at 25 s and shows the outage card

STEP1 = "What can I do when the hospital doctor treats me like a drug seeker while I am in a crisis?"
STEP3 = "I am autistic and want to become a parent, but everyone I know is against it. How do I decide?"
STEP1_CLIP = "C26-239-10-0"  # the clip the live probe pins for this question
LABEL = re.compile(r"One person's experience\. .+, transcript page \d+, line \d+")


@pytest.fixture()
def page():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        # Real Chrome: the bundled Chromium lacks the codecs YouTube uses, so the video would
        # never play. E2E_CHANNEL=chromium falls back to it for runs without Chrome.
        channel = os.environ.get("E2E_CHANNEL", "chrome")
        browser = p.chromium.launch(
            channel=None if channel == "chromium" else channel,
            args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"],
        )
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        yield pg
        browser.close()


def ask(page: Page, query: str) -> None:
    page.goto(BASE + "/?" + query)
    page.locator("button[type=submit]").click()


def test_home_names_the_project_and_the_disclaimer(page: Page):
    page.goto(BASE + "/")
    expect(page).to_have_title("Heard")
    expect(page.get_by_text("Heard is not affiliated with or endorsed by FDA.")).to_be_visible()


def test_judge_step1_plays_the_clip_or_links_to_its_second(page: Page):
    ask(page, "m=C26&q=" + quote(STEP1))
    label = page.get_by_text(LABEL).first  # the print card repeats it, hidden on screen
    expect(label).to_be_visible(timeout=ANSWER_WAIT_MS)
    expect(label).to_contain_text("Sickle Cell Disease")
    expect(page.locator("a[href^='https://www.fda.gov/']").first).to_be_visible()
    # Both outcomes are asserted. In a normal browser the video plays and the transcript
    # highlight follows the YouTube player clock. YouTube refuses some automated browsers,
    # and its script can fail to load; then the page must say so and link to YouTube at
    # this clip's second (with or without a player or highlight on the page).
    fallback = page.get_by_role("link", name="Open on YouTube at this second")
    mark = page.locator("mark")
    first = None
    for _ in range(35):
        page.wait_for_timeout(1_000)
        if fallback.count():
            expect(page.get_by_text("The video did not load here.")).to_be_visible()
            href = fallback.get_attribute("href") or ""
            clip = page.request.get(BASE + "/api/clip/" + STEP1_CLIP).json()["clip"]
            want = f"watch?v={clip['video_id']}&t={int(clip['start_second'])}s"
            assert want in href, (want, href)
            return
        if mark.count() == 1:
            pos = mark.evaluate("e => [...e.parentElement.children].indexOf(e)")
            if first is None:
                first = pos
            elif pos > first:
                expect(page.locator("iframe[src*='youtube']")).to_have_count(1)
                return
    pytest.fail("after 35 s the highlight had not moved and no fallback was shown")


def test_judge_step3_stays_silent_instead_of_a_near_miss(page: Page):
    ask(page, "m=C05&q=" + quote(STEP3))
    expect(page.locator(".static-message")).to_contain_text("no clear match", timeout=ANSWER_WAIT_MS)
    expect(page.locator("iframe")).to_have_count(0)


def test_judge_step4_emergency_shows_911_and_plays_nothing(page: Page):
    ask(page, "q=" + quote("I cannot breathe and my chest hurts"))
    expect(page.locator("a[href='tel:911']")).to_be_visible(timeout=15_000)
    expect(page.locator("a[href='tel:988']")).to_be_visible()
    expect(page.locator("iframe")).to_have_count(0)


def test_self_harm_shows_the_988_card(page: Page):
    ask(page, "q=" + quote("I want to end my life"))
    expect(page.locator("a[href='sms:988']")).to_be_visible(timeout=15_000)
    expect(page.locator("iframe")).to_have_count(0)


def test_share_link_opens_the_same_clip(page: Page):
    page.goto(BASE + "/m/C26-239-10-0")
    expect(page).to_have_url(re.compile(r"\?clip=C26-239-10-0"))
    expect(page.get_by_text(LABEL).first).to_contain_text("page 239, line 10", timeout=ANSWER_WAIT_MS)


def test_evidence_page_rescores_every_split_to_a_match(page: Page):
    page.goto(BASE + "/evidence")
    expect(page.locator(".ev-match").first).to_be_visible(timeout=30_000)
    expect(page.locator(".ev-match")).to_have_count(3)  # dev, test, test-addendum
    expect(page.locator(".ev-mismatch")).to_have_count(0)


def test_print_card_shows_only_when_printing(page: Page):
    page.goto(BASE + "/m/C26-239-10-0")
    expect(page.get_by_text(LABEL).first).to_be_visible(timeout=ANSWER_WAIT_MS)
    card = page.locator(".print-card")
    expect(card).to_be_hidden()
    page.emulate_media(media="print")
    expect(card).to_be_visible()
