import { test } from "node:test";
import assert from "node:assert/strict";
import { reduceEffectsFrom } from "./effects.mjs";

test('("1", false) is true', () => {
  assert.equal(reduceEffectsFrom("1", false), true);
});

test('("0", true) is false', () => {
  assert.equal(reduceEffectsFrom("0", true), false);
});

test('(null, true) is true', () => {
  assert.equal(reduceEffectsFrom(null, true), true);
});

test('(null, false) is false', () => {
  assert.equal(reduceEffectsFrom(null, false), false);
});

test('("junk", false) is false', () => {
  assert.equal(reduceEffectsFrom("junk", false), false);
});
