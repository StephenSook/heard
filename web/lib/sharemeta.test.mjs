import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

import nextConfig from "../next.config.mjs";
import { PREVIEW_BOT_RE, apiOrigin, isPreviewBot, shareTitle, SHARE_DESCRIPTION } from "./sharemeta.mjs";

const require = createRequire(import.meta.url);
const { HTML_LIMITED_BOT_UA_RE } = require("next/dist/shared/lib/router/utils/html-bots.js");

const BROWSERS = [
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.0 Safari/605.1.15",
  "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.0 Mobile/15E148 Safari/604.1",
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
  "Mozilla/5.0 (Linux; Android 17; Pixel 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0 Mobile Safari/537.36",
];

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

test("the share page fetches from a server-side origin, never a request header, and refuses redirects", () => {
  const page = readFileSync(new URL("../app/m/[id]/page.tsx", import.meta.url), "utf8");
  const start = page.indexOf("async function clipLabel");
  const end = page.indexOf("export async function generateMetadata");
  assert.ok(start >= 0 && end > start, "clipLabel comes before generateMetadata");
  const fetcher = page.slice(start, end);
  assert.doesNotMatch(page, /x-forwarded-host/i);
  assert.doesNotMatch(page, /x-forwarded-proto/i);
  assert.doesNotMatch(page, /\.get\(\s*["']host["']\s*\)/i);
  assert.doesNotMatch(fetcher, /headers\(\)/);
  assert.match(fetcher, /apiOrigin\(/);
  assert.match(fetcher, /redirect:\s*"error"/);
});

test("apiOrigin is fixed by the deployment, not by the request", () => {
  assert.equal(
    apiOrigin({ NODE_ENV: "production", VERCEL_ENV: "production", VERCEL_URL: "heard-web-abc.vercel.app" }),
    "https://heard-voices.vercel.app",
  );
  assert.equal(apiOrigin({ NODE_ENV: "production" }), "https://heard-voices.vercel.app");
  assert.equal(
    apiOrigin({ NODE_ENV: "production", VERCEL_ENV: "preview", VERCEL_URL: "heard-web-git-x.vercel.app" }),
    "https://heard-web-git-x.vercel.app",
  );
  assert.equal(apiOrigin({ NODE_ENV: "development" }), "http://127.0.0.1:8000");
  // A preview without a plain deployment host makes no fetch (the generic card).
  assert.equal(apiOrigin({ NODE_ENV: "production", VERCEL_ENV: "preview" }), null);
  assert.equal(apiOrigin({ NODE_ENV: "production", VERCEL_ENV: "preview", VERCEL_URL: "evil.example/@x" }), null);
});

// Next keeps only the pattern's source and compiles it with the "i" flag
// (next/dist/server/lib/streaming-metadata.js), so the test does the same.
function limitedBots() {
  assert.ok(nextConfig.htmlLimitedBots instanceof RegExp, "next.config sets htmlLimitedBots");
  return new RegExp(nextConfig.htmlLimitedBots.source, "i");
}

test("every preview bot and every Next default bot gets blocking metadata", () => {
  const re = limitedBots();
  for (const ua of [
    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
    "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
    "Mozilla/5.0 (compatible; Discordbot/2.0; +https://discordapp.com)",
    "TelegramBot (like TwitterBot)",
    "Mozilla/5.0 (compatible; Bluesky Cardyb/1.1; +mailto:support@bsky.app)",
    "Iframely/1.3.1 (+https://iframely.com/docs/about)",
    "Mozilla/5.0 (compatible; Google-InspectionTool/1.0)",
    "AdsBot-Google (+http://www.google.com/adsbot.html)",
  ]) {
    assert.match(ua, re, ua);
  }
  // Nothing is dropped from either list.
  assert.ok(re.source.includes(HTML_LIMITED_BOT_UA_RE.source), "keeps Next's default list");
  assert.ok(re.source.includes(PREVIEW_BOT_RE.source), "adds every preview bot");
});

test("people's browsers keep streaming metadata", () => {
  const re = limitedBots();
  for (const ua of BROWSERS) {
    assert.doesNotMatch(ua, re, ua);
  }
});
