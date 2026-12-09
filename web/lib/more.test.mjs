import { test } from "node:test";
import assert from "node:assert/strict";
import { nextLabel, meetingOf } from "./more.mjs";

test("nextLabel returns Patient N of total", () => {
  assert.equal(nextLabel(0, 3), "Patient 1 of 3");
  assert.equal(nextLabel(1, 3), "Patient 2 of 3");
  assert.equal(nextLabel(2, 3), "Patient 3 of 3");
});

test("nextLabel index 0 total 1", () => {
  assert.equal(nextLabel(0, 1), "Patient 1 of 1");
});

test("meetingOf returns part before first hyphen", () => {
  assert.equal(meetingOf("C26-abc-123"), "C26");
  assert.equal(meetingOf("PFDD2019-xyz"), "PFDD2019");
});

test("meetingOf no hyphen returns whole string", () => {
  assert.equal(meetingOf("C26"), "C26");
});
