import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { isPreviewBot, shareTitle, SHARE_DESCRIPTION } from "./sharemeta.mjs";

test("link preview bots are recognised", () => {
  for (const ua of [
    "facebookexternalhit/1.1 Facebot Twitterbot/1.0",
    "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
    "Mozilla/5.0 (compatible; Discordbot/2.0; +https://discordapp.com)",
    "WhatsApp/2.23.20.0",
    "LinkedInBot/1.0 (compatible; Mozilla/5.0)",
    "TelegramBot (like TwitterBot)",
  ]) {
    assert.equal(isPreviewBot(ua), true, ua);
  }
});

test("people's browsers are not preview bots", () => {
  for (const ua of [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.0 Safari/605.1.15",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    "Mozilla/5.0 (Linux; Android 17; Pixel 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0 Mobile Safari/537.36",
    "",
  ]) {
    assert.equal(isPreviewBot(ua), false, ua);
  }
  assert.equal(isPreviewBot(null), false);
});

test("shareTitle keeps the meeting and date and drops the page and line", () => {
  assert.equal(
    shareTitle("One person's experience. FDA patient meeting on Sickle Cell Disease, February 7, 2014, transcript page 239, line 10"),
    "One person's experience: FDA patient meeting on Sickle Cell Disease, February 7, 2014",
  );
});

test("shareTitle refuses anything that is not a clip label", () => {
  assert.equal(shareTitle(null), null);
  assert.equal(shareTitle(""), null);
  assert.equal(shareTitle("No one in these meetings spoke to that question."), null);
});

test("preview strings are ASCII", () => {
  assert.match(SHARE_DESCRIPTION, /^[\x20-\x7e]+$/);
});

test("the share page uses the helpers and keeps the image", () => {
  const page = readFileSync(new URL("../app/m/[id]/page.tsx", import.meta.url), "utf8");
  assert.match(page, /export async function generateMetadata/);
  assert.match(page, /isPreviewBot\(/);
  assert.match(page, /images: \["\/opengraph-image\.png"\]/);
  assert.match(page, /redirect\("\/\?clip=" \+ encodeURIComponent\(id\)\)/);
});
