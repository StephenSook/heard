import { test } from "node:test";
import assert from "node:assert/strict";
import { wrapIndex, loopOffset, tapePose, nearestTarget } from "./deck.mjs";

const EPS = 1e-6;

function near(a, b, eps = EPS) {
  assert.ok(Math.abs(a - b) <= eps, `expected ${a} to be within ${eps} of ${b}`);
}

test("wrapIndex(-1, 5) is 4", () => {
  assert.strictEqual(wrapIndex(-1, 5), 4);
});

test("wrapIndex(7, 5) is 2", () => {
  assert.strictEqual(wrapIndex(7, 5), 2);
});

test("wrapIndex(3, 0) is 0", () => {
  assert.strictEqual(wrapIndex(3, 0), 0);
});

test("loopOffset(4, 0, 5) is -1", () => {
  assert.strictEqual(loopOffset(4, 0, 5), -1);
});

test("loopOffset(1, 0, 5) is 1", () => {
  assert.strictEqual(loopOffset(1, 0, 5), 1);
});

test("loopOffset(0, 4.5, 5) is 0.5", () => {
  near(loopOffset(0, 4.5, 5), 0.5);
});

test("tapePose(0, 100): x 0, drop 0, rotate 0, hidden false", () => {
  const p = tapePose(0, 100);
  near(p.x, 0);
  near(p.drop, 0);
  near(p.rotate, 0);
  assert.strictEqual(p.hidden, false);
});

test("tapePose(400, 100): theta=1, correct x, drop, rotate, not hidden", () => {
  // R = 400, theta = 400/400 = 1
  const p = tapePose(400, 100);
  near(p.x, 400 * Math.sin(1));
  near(p.drop, 400 * (1 - Math.cos(1)));
  near(p.rotate, -1);
  assert.strictEqual(p.hidden, false);
});

test("tapePose(500, 100): hidden true", () => {
  // R = 400, theta = 500/400 = 1.25 > 1.2
  const p = tapePose(500, 100);
  assert.strictEqual(p.hidden, true);
});

test("nearestTarget(0, 20, 21) === -1", () => {
  assert.strictEqual(nearestTarget(0, 20, 21), -1);
});

test("nearestTarget(20, 0, 21) === 21", () => {
  assert.strictEqual(nearestTarget(20, 0, 21), 21);
});

test("nearestTarget(5, 7, 21) === 7", () => {
  assert.strictEqual(nearestTarget(5, 7, 21), 7);
});

test("nearestTarget(-1, 3, 21) === 3", () => {
  assert.strictEqual(nearestTarget(-1, 3, 21), 3);
});
