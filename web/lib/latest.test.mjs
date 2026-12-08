import { test } from "node:test";
import assert from "node:assert/strict";
import { makeLatest } from "./latest.mjs";

test("isLatest(0) is false before any next()", () => {
  const latest = makeLatest();
  assert.equal(latest.isLatest(0), false);
});

test("isLatest(a) false and isLatest(b) true after a=next(), b=next()", () => {
  const latest = makeLatest();
  const a = latest.next();
  const b = latest.next();
  assert.equal(latest.isLatest(a), false);
  assert.equal(latest.isLatest(b), true);
});
