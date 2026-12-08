import { test } from "node:test";
import assert from "node:assert/strict";
import { activeWordIndex, mergeNotice } from "./highlight.mjs";

test("activeWordIndex: times [1, 2, null, 4]", () => {
  const times = [1, 2, null, 4];
  assert.equal(activeWordIndex(times, 0.5), -1);
  assert.equal(activeWordIndex(times, 1), 0);
  assert.equal(activeWordIndex(times, 3.9), 1);
  assert.equal(activeWordIndex(times, 4), 3);
  assert.equal(activeWordIndex(times, 99), 3);
});

test("activeWordIndex: empty list gives -1", () => {
  assert.equal(activeWordIndex([], 5), -1);
});

test("mergeNotice: deduplicates lines and links", () => {
  const result = mergeNotice(
    { lines: ["a", "b"], links: ["x"] },
    { lines: ["b", "c"], links: ["x"] }
  );
  assert.deepEqual(result, { lines: ["a", "b", "c"], links: ["x"] });
});

test("mergeNotice(null, undefined) gives null", () => {
  assert.equal(mergeNotice(null, undefined), null);
});
