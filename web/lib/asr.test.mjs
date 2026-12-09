import { test } from "node:test";
import assert from "node:assert/strict";
import { ASR_SOURCE, ASR_FILES, asrRedirects, micSupported, dictationText } from "./asr.mjs";

// asrRedirects: 11 redirects
test("asrRedirects: returns 11 redirects", () => {
  const redirects = asrRedirects();
  assert.equal(redirects.length, 11);
});

test("asrRedirects: every destination starts with ASR_SOURCE and commit", () => {
  const commit = "c3f59960a21ecac56964cf3e01dd01945c3bf173";
  for (const r of asrRedirects()) {
    assert.ok(r.destination.startsWith(ASR_SOURCE), `destination should start with ASR_SOURCE: ${r.destination}`);
    assert.ok(r.destination.includes(commit), `destination should include commit: ${r.destination}`);
  }
});

test("asrRedirects: no source contains ..", () => {
  for (const r of asrRedirects()) {
    assert.ok(!r.source.includes(".."), `source must not contain ..: ${r.source}`);
  }
});

test("asrRedirects: sources match ASR_FILES with leading slash", () => {
  const redirects = asrRedirects();
  for (let i = 0; i < ASR_FILES.length; i++) {
    assert.equal(redirects[i].source, "/" + ASR_FILES[i]);
  }
});

// micSupported
test("micSupported: false for iPhone", () => {
  assert.equal(
    micSupported({ hasGpu: true, userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)" }),
    false
  );
});

test("micSupported: false for Android", () => {
  assert.equal(
    micSupported({ hasGpu: true, userAgent: "Mozilla/5.0 (Linux; Android 14; Pixel 8)" }),
    false
  );
});

test("micSupported: false when no GPU", () => {
  assert.equal(
    micSupported({ hasGpu: false, userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120" }),
    false
  );
});

test("micSupported: true for desktop Chrome", () => {
  assert.equal(
    micSupported({ hasGpu: true, userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36" }),
    true
  );
});

// dictationText
test("dictationText: committed string only", () => {
  assert.equal(dictationText({ committed: "Hello world" }), "Hello world");
});

test("dictationText: tentative only", () => {
  assert.equal(dictationText({ committed: "", tentative: "some words" }), "some words");
});

test("dictationText: committed string with tentative", () => {
  assert.equal(
    dictationText({ committed: "First sentence.", tentative: "second part" }),
    "First sentence. second part"
  );
});

test("dictationText: multi-segment string joined with double newlines then collapsed", () => {
  assert.equal(
    dictationText({ committed: "I get pain.\n\nIt is bad.", tentative: "every day" }),
    "I get pain. It is bad. every day"
  );
});

test("dictationText: multi-segment string committed only", () => {
  assert.equal(
    dictationText({ committed: "I get pain.\n\nIt is bad." }),
    "I get pain. It is bad."
  );
});

test("dictationText: extra whitespace collapsed", () => {
  assert.equal(dictationText({ committed: "  hello  ", tentative: "  world  " }), "hello world");
});

test("dictationText: empty string and undefined give empty string", () => {
  assert.equal(dictationText({}), "");
  assert.equal(dictationText({ committed: "", tentative: undefined }), "");
  assert.equal(dictationText(), "");
});

test("dictationText: array committed still works (backward compat)", () => {
  assert.equal(
    dictationText({ committed: ["I get pain.", "It is bad."], tentative: "every day" }),
    "I get pain. It is bad. every day"
  );
});
