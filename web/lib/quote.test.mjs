import { test } from "node:test";
import assert from "node:assert/strict";
import { quoteIsFull } from "./quote.mjs";

test("quoteIsFull: failed=true returns true", () => {
  assert.equal(quoteIsFull({ failed: true, tapToPlay: false, playerState: 1 }), true);
});

test("quoteIsFull: tapToPlay=true returns true", () => {
  assert.equal(quoteIsFull({ failed: false, tapToPlay: true, playerState: null }), true);
});

test("quoteIsFull: playerState=0 (ended) returns true", () => {
  assert.equal(quoteIsFull({ failed: false, tapToPlay: false, playerState: 0 }), true);
});

test("quoteIsFull: playerState=2 (paused) returns true", () => {
  assert.equal(quoteIsFull({ failed: false, tapToPlay: false, playerState: 2 }), true);
});

test("quoteIsFull: playerState=null returns false", () => {
  assert.equal(quoteIsFull({ failed: false, tapToPlay: false, playerState: null }), false);
});

test("quoteIsFull: playerState=-1 (unstarted) returns false", () => {
  assert.equal(quoteIsFull({ failed: false, tapToPlay: false, playerState: -1 }), false);
});

test("quoteIsFull: playerState=1 (playing) returns false", () => {
  assert.equal(quoteIsFull({ failed: false, tapToPlay: false, playerState: 1 }), false);
});

test("quoteIsFull: playerState=3 (buffering) returns false", () => {
  assert.equal(quoteIsFull({ failed: false, tapToPlay: false, playerState: 3 }), false);
});

test("quoteIsFull: playerState=5 (cued) returns false", () => {
  assert.equal(quoteIsFull({ failed: false, tapToPlay: false, playerState: 5 }), false);
});
