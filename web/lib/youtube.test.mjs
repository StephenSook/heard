import { test } from "node:test";
import assert from "node:assert/strict";
import { watchUrlAt } from "./youtube.mjs";

test("normal value produces correct URL", () => {
  assert.equal(
    watchUrlAt("abc123", 90),
    "https://www.youtube.com/watch?v=abc123&t=90s"
  );
});

test("fractional second is floored", () => {
  assert.equal(
    watchUrlAt("abc123", 90.9),
    "https://www.youtube.com/watch?v=abc123&t=90s"
  );
});

test("negative second clamps to 0", () => {
  assert.equal(
    watchUrlAt("abc123", -5),
    "https://www.youtube.com/watch?v=abc123&t=0s"
  );
});

test("video id that needs encoding is encoded", () => {
  assert.equal(
    watchUrlAt("a b+c", 10),
    "https://www.youtube.com/watch?v=a%20b%2Bc&t=10s"
  );
});
