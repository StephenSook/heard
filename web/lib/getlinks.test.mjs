import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  ANDROID_RELEASES,
  IOS_APP_STORE,
  IOS_APPROVED,
  getRedirects,
} from "./getlinks.mjs";

test("/get/android is a temporary redirect to the latest GitHub release", () => {
  const r = getRedirects().find((x) => x.source === "/get/android");
  assert.ok(r, "missing /get/android");
  assert.equal(r.destination, "https://github.com/StephenSook/heard/releases/latest");
  assert.equal(r.destination, ANDROID_RELEASES);
  assert.equal(r.permanent, false);
});

test("/get/ios is not redirected while the App Store review is pending", () => {
  assert.equal(IOS_APPROVED, false);
  assert.equal(
    getRedirects().find((x) => x.source === "/get/ios"),
    undefined,
  );
});

test("/get/ios redirects to the store page once approved", () => {
  const r = getRedirects({ iosApproved: true }).find((x) => x.source === "/get/ios");
  assert.ok(r);
  assert.equal(r.destination, "https://apps.apple.com/app/id6844820701");
  assert.equal(r.destination, IOS_APP_STORE);
  assert.equal(r.permanent, false);
});

test("the in-review page says so and never links the unapproved store page", () => {
  const src = readFileSync(new URL("../app/get/ios/page.tsx", import.meta.url), "utf8");
  assert.match(src, /App Store review/);
  assert.match(src, /href="\/"/);
  assert.doesNotMatch(src, /apps\.apple\.com/);
});

test("next.config wires getRedirects", () => {
  const src = readFileSync(new URL("../next.config.mjs", import.meta.url), "utf8");
  assert.match(src, /getRedirects\(\)/);
});

test("isLiveOnAppStore is true only when Apple's lookup lists Heard's own app id", async () => {
  const { isLiveOnAppStore, IOS_APP_ID } = await import("./getlinks.mjs");
  assert.equal(IOS_APP_ID, "6844820701");
  assert.equal(isLiveOnAppStore({ resultCount: 0, results: [] }), false);
  assert.equal(isLiveOnAppStore({ resultCount: 1, results: [{ trackId: 6844820701 }] }), true);
  assert.equal(isLiveOnAppStore({ resultCount: 1, results: [{ trackId: 123 }] }), false);
  for (const junk of [null, undefined, "x", {}, { resultCount: "1" }, { resultCount: 1 }]) {
    assert.equal(isLiveOnAppStore(junk), false);
  }
});

test("/get/ios checks the App Store at request time and redirects outside any try", () => {
  const src = readFileSync(new URL("../app/get/ios/page.tsx", import.meta.url), "utf8");
  assert.match(src, /await connection\(\)/);
  assert.match(src, /IOS_LOOKUP/);
  assert.match(src, /isLiveOnAppStore\(/);
  assert.match(src, /if \(await appIsLive\(\)\) redirect\(IOS_APP_STORE\);/);
  assert.match(src, /revalidate: 900/);
  assert.match(src, /AbortSignal\.timeout\(/);
});
