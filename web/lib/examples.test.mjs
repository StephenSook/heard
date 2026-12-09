import { test } from "node:test";
import assert from "node:assert/strict";
import { EXAMPLES } from "./examples.mjs";

test("three examples", () => {
  assert.equal(EXAMPLES.length, 3);
});

test("each meeting_id matches /^C\\d\\d$/", () => {
  for (const ex of EXAMPLES) {
    assert.match(ex.meeting_id, /^C\d\d$/);
  }
});

test("each question is ASCII", () => {
  for (const ex of EXAMPLES) {
    assert.ok(
      /^[\x20-\x7E\n]+$/.test(ex.question),
      "question contains non-ASCII: " + ex.question
    );
  }
});

test("first example equals judge page text for C26", () => {
  assert.equal(EXAMPLES[0].meeting_id, "C26");
  assert.equal(
    EXAMPLES[0].question,
    "What can I do when the hospital doctor treats me like a drug seeker while I am in a crisis?"
  );
});

test("second example equals judge page text for C02", () => {
  assert.equal(EXAMPLES[1].meeting_id, "C02");
  assert.equal(
    EXAMPLES[1].question,
    "What do I do when my doctors do not believe that my brain fog and severe fatigue are real?"
  );
});

test("third example equals judge page text for C05", () => {
  assert.equal(EXAMPLES[2].meeting_id, "C05");
  assert.equal(
    EXAMPLES[2].question,
    "I am autistic and want to become a parent, but everyone I know is against it. How do I decide?"
  );
});
