import { test } from "node:test";
import assert from "node:assert/strict";
import { prefillFrom } from "./prefill.mjs";

const IDS = ["C26", "C02", "C05"];

test("both present", () => {
  const { question, meetingId } = prefillFrom("?q=hello+world&m=C26", IDS);
  assert.equal(question, "hello world");
  assert.equal(meetingId, "C26");
});

test("unknown m is null", () => {
  const { question, meetingId } = prefillFrom("?q=hi&m=ZZZZ", IDS);
  assert.equal(question, "hi");
  assert.equal(meetingId, null);
});

test("no parameters", () => {
  const { question, meetingId } = prefillFrom("", IDS);
  assert.equal(question, "");
  assert.equal(meetingId, null);
});

test("q longer than 500 characters is trimmed to 500", () => {
  const long = "a".repeat(600);
  const { question } = prefillFrom("?q=" + long, IDS);
  assert.equal(question.length, 500);
  assert.equal(question, "a".repeat(500));
});

test("q with encoded spaces and a question mark", () => {
  const raw = "What%20does%20it%20mean%3F";
  const { question } = prefillFrom("?q=" + raw, IDS);
  assert.equal(question, "What does it mean?");
});

test("a meeting from the address also turns the deck to its tape", async () => {
  const { readFileSync } = await import("node:fs");
  const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
  const i = page.indexOf("prefillFrom(window.location.search, ids)");
  assert.ok(i > 0);
  const block = page.slice(i, i + 400);
  assert.match(block, /setSpinTo\(mid\)/);
});
