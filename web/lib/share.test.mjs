import { test } from "node:test";
import assert from "node:assert/strict";
import { shareUrl, isClipId } from "./share.mjs";

test("shareUrl: combines origin and encoded id", () => {
  assert.equal(shareUrl("C26-1-2-3", "https://example.com"), "https://example.com/m/C26-1-2-3");
});

test("shareUrl: encodes special chars in id", () => {
  assert.equal(shareUrl("C26-1-2-3", "https://example.com"), "https://example.com/m/C26-1-2-3");
});

test("isClipId: accepts valid id", () => {
  assert.equal(isClipId("C26-1-2-3"), true);
});

test("isClipId: accepts multi-digit segments", () => {
  assert.equal(isClipId("C26-123-4567-89"), true);
});

test("isClipId: rejects path traversal", () => {
  assert.equal(isClipId("../x"), false);
});

test("isClipId: rejects too-short id", () => {
  assert.equal(isClipId("C26-1"), false);
});

test("isClipId: rejects empty string", () => {
  assert.equal(isClipId(""), false);
});

test("isClipId: rejects lowercase c", () => {
  assert.equal(isClipId("c26-1-2-3"), false);
});

test("isClipId: rejects extra trailing segment", () => {
  assert.equal(isClipId("C26-1-2-3-4"), false);
});
