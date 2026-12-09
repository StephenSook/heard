import { strict as assert } from "node:assert";
import { test } from "node:test";
import { percent, systemRows, splitTitle, formatP, excludedLabel } from "./evidence.mjs";

test("percent(0.2615) rounds to 26%", () => {
  assert.equal(percent(0.2615), "26%");
});

test("percent(0.512) rounds to 51%", () => {
  assert.equal(percent(0.512), "51%");
});

const fakeSplit = {
  n: 50,
  systems: {
    engine:  { right: 30, wrong_clip: 5, missed: 10, false_card: 5, interval95: [0.2615, 0.512] },
    keyword: { right: 20, wrong_clip: 8, missed: 18, false_card: 4, interval95: [0.30, 0.60] },
    never:   { right: 10, wrong_clip: 0, missed: 40, false_card: 0, interval95: [0.10, 0.30] },
  },
};

test("systemRows returns three rows in order engine, keyword, never", () => {
  const rows = systemRows(fakeSplit);
  assert.equal(rows.length, 3);
  assert.equal(rows[0].name, "Heard");
  assert.equal(rows[1].name, "Keyword search");
  assert.equal(rows[2].name, "Never plays");
});

test("systemRows passes split.n as n for every row", () => {
  const rows = systemRows(fakeSplit);
  for (const row of rows) {
    assert.equal(row.n, 50);
  }
});

test("systemRows interval text is '26% to 51%' for engine row", () => {
  const rows = systemRows(fakeSplit);
  assert.equal(rows[0].interval, "26% to 51%");
});

test("splitTitle dev", () => {
  assert.equal(splitTitle("dev"), "Dev questions (used while building)");
});

test("splitTitle test", () => {
  assert.equal(splitTitle("test"), "Test questions (scored once, at the end)");
});

test("splitTitle unknown passes through", () => {
  assert.equal(splitTitle("other"), "other");
});

test("formatP 0.000388 -> p = 0.0004", () => {
  assert.equal(formatP(0.000388), "p = 0.0004");
});

test("formatP 0.00003 -> p < 0.0001", () => {
  assert.equal(formatP(0.00003), "p < 0.0001");
});

test("formatP 0.0347 -> p = 0.035", () => {
  assert.equal(formatP(0.0347), "p = 0.035");
});

test("formatP 0.5 -> p = 0.500", () => {
  assert.equal(formatP(0.5), "p = 0.500");
});

test("excludedLabel disputed", () => {
  assert.equal(excludedLabel("disputed", 3), "Labels still disputed: 3");
});

test("excludedLabel not_indexed", () => {
  assert.equal(excludedLabel("not_indexed", 5), "Meeting not in the index: 5");
});

test("excludedLabel unlabeled", () => {
  assert.equal(excludedLabel("unlabeled", 2), "No labels: 2");
});

test("excludedLabel unknown key", () => {
  assert.equal(excludedLabel("other_reason", 7), "Left out (other_reason): 7");
});

test("splitTitle test-addendum", () => {
  assert.equal(splitTitle("test-addendum"), "Four meetings added December 9 (test questions, scored once)");
});
