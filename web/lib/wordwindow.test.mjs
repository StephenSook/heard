import { test } from "node:test";
import assert from "node:assert/strict";
import { scrollTopFor } from "./wordwindow.mjs";

test("(0, 50) gives 0", () => {
  assert.equal(scrollTopFor(0, 50), 0);
});

test("(100, 50) gives 50", () => {
  assert.equal(scrollTopFor(100, 50), 50);
});

test("(275, 55) gives 220", () => {
  assert.equal(scrollTopFor(275, 55), 220);
});

test("(null, 50) gives 0", () => {
  assert.equal(scrollTopFor(null, 50), 0);
});

test("(-5, 50) gives 0", () => {
  assert.equal(scrollTopFor(-5, 50), 0);
});
