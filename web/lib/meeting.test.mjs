import { test } from "node:test";
import assert from "node:assert/strict";
import { meetingIdOf } from "./meeting.mjs";
import { yearOf } from "./meeting.mjs";

test('meetingIdOf("C01-23-13-0") gives "C01"', () => {
  assert.equal(meetingIdOf("C01-23-13-0"), "C01");
});

test('meetingIdOf("") gives ""', () => {
  assert.equal(meetingIdOf(""), "");
});

test('yearOf("August 25, 2026") gives "2026"', () => {
  assert.equal(yearOf("August 25, 2026"), "2026");
});

test('yearOf("") gives ""', () => {
  assert.equal(yearOf(""), "");
});

test('yearOf("soon") gives ""', () => {
  assert.equal(yearOf("soon"), "");
});
