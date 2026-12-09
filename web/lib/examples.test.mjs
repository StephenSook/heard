import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { EXAMPLES } from "./examples.mjs";

// Parse data/meetings.csv into a map of meeting_id -> condition
const __dir = dirname(fileURLToPath(import.meta.url));
const csvPath = resolve(__dir, "../../data/meetings.csv");
const csvLines = readFileSync(csvPath, "utf8").trim().split("\n").slice(1);
const conditionByMeetingId = {};
for (const line of csvLines) {
  // Handle quoted fields (e.g. "Hemophilia A, Hemophilia B, ...")
  const m = line.match(/^(C\d\d),("(?:[^"]|"")*"|[^,]*),/);
  if (m) {
    const id = m[1];
    const condition = m[2].startsWith('"') ? m[2].slice(1, -1).replace(/""/g, '"') : m[2];
    conditionByMeetingId[id] = condition;
  }
}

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

test("each label appears in that meeting condition in data/meetings.csv", () => {
  for (const ex of EXAMPLES) {
    const condition = conditionByMeetingId[ex.meeting_id];
    assert.ok(
      condition !== undefined,
      "meeting_id not found in CSV: " + ex.meeting_id
    );
    assert.ok(
      condition.toLowerCase().includes(ex.label.toLowerCase()),
      "label '" + ex.label + "' not found in condition '" + condition + "' for " + ex.meeting_id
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
    "How do people keep working with long COVID when they have no energy left after the workday?"
  );
});

test("third example equals judge page text for C05", () => {
  assert.equal(EXAMPLES[2].meeting_id, "C05");
  assert.equal(
    EXAMPLES[2].question,
    "I am autistic and want to become a parent, but everyone I know is against it. How do I decide?"
  );
});
