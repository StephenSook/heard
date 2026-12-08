import { test } from "node:test";
import assert from "node:assert/strict";
import { formatTimecode } from "./timecode.mjs";

test("0 gives 00:00:00", () => {
  assert.equal(formatTimecode(0), "00:00:00");
});

test("7136.4 gives 01:58:56", () => {
  assert.equal(formatTimecode(7136.4), "01:58:56");
});

test("59.99 gives 00:00:59", () => {
  assert.equal(formatTimecode(59.99), "00:00:59");
});

test("360000 gives 100:00:00", () => {
  assert.equal(formatTimecode(360000), "100:00:00");
});

test("-1 gives --:--:--", () => {
  assert.equal(formatTimecode(-1), "--:--:--");
});

test("NaN gives --:--:--", () => {
  assert.equal(formatTimecode(NaN), "--:--:--");
});

test("null gives --:--:--", () => {
  assert.equal(formatTimecode(null), "--:--:--");
});
