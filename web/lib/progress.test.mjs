import { test } from "node:test";
import assert from "node:assert/strict";
import { chase, targetOf } from "./progress.mjs";

function near(actual, expected, msg) {
  assert.ok(
    Math.abs(actual - expected) < 0.01,
    `${msg}: got ${actual}, expected ~${expected}`
  );
}

test("chase(0, 50, 0.1, false) is about 19.67", () => {
  near(chase(0, 50, 0.1, false), 19.67, "chase basic advance");
});

test("chase(90, 100, 1, false) is about 96.42 (dt capped at 0.25, goal 99)", () => {
  near(chase(90, 100, 1, false), 96.42, "chase capped dt and goal 99");
});

test("chase(60, 40, 0.1, false) is 60 (never goes below shown)", () => {
  assert.strictEqual(chase(60, 40, 0.1, false), 60);
});

test("chase(99.6, 100, 0.25, true) is 100 (snaps when above 99.5)", () => {
  assert.strictEqual(chase(99.6, 100, 0.25, true), 100);
});

test("chase(0, 100, 10, true) is about 71.35 (dt capped, not yet above 99.5)", () => {
  near(chase(0, 100, 10, true), 71.35, "chase large dt capped");
});

test("targetOf(1, 3) is about 33.33", () => {
  near(targetOf(1, 3), 33.33, "targetOf fraction");
});

test("targetOf(0, 0) is 0", () => {
  assert.strictEqual(targetOf(0, 0), 0);
});
