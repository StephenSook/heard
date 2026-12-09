import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { isAnswer } from "./deadline.mjs";
import {
  MAX_NEXT_MEETINGS,
  nextMeetingButtons,
  nextMeetingRequest,
  searchAllShown,
} from "./nextmeetings.mjs";

const LONG_COVID = { meeting_id: "C02", condition: "Long COVID", date: "April 25, 2023" };
const SICKLE = { meeting_id: "C26", condition: "Sickle Cell Disease", date: "February 7, 2014" };
const WOUNDS = { meeting_id: "C01", condition: "Nonhealing Chronic Wounds", date: "August 25, 2026" };

test("next meetings become one button each, closest first", () => {
  assert.deepEqual(nextMeetingButtons([LONG_COVID, SICKLE], null), [
    { meeting_id: "C02", label: "Try Long COVID, April 25, 2023" },
    { meeting_id: "C26", label: "Try Sickle Cell Disease, February 7, 2014" },
  ]);
});

test("no next meetings, or not a list, gives no buttons", () => {
  for (const value of [undefined, null, [], "C02", 7, {}, { meeting_id: "C02" }]) {
    assert.deepEqual(nextMeetingButtons(value, null), [], String(value));
  }
});

test("bad entries are skipped and the good ones kept", () => {
  const out = nextMeetingButtons(
    [
      null,
      "C02",
      { meeting_id: 2, condition: "Long COVID", date: "April 25, 2023" },
      { meeting_id: "C02; drop", condition: "Long COVID", date: "April 25, 2023" },
      { meeting_id: "C02", condition: "", date: "April 25, 2023" },
      { meeting_id: "C02", condition: "Long COVID" },
      { meeting_id: "C02", condition: "   ", date: "April 25, 2023" },
      SICKLE,
    ],
    null
  );
  assert.deepEqual(out, [{ meeting_id: "C26", label: "Try Sickle Cell Disease, February 7, 2014" }]);
});

test("the meeting just searched, and repeats, are never offered", () => {
  assert.deepEqual(
    nextMeetingButtons([LONG_COVID, LONG_COVID, SICKLE], "C02").map((b) => b.meeting_id),
    ["C26"]
  );
});

test("at most two buttons", () => {
  assert.equal(MAX_NEXT_MEETINGS, 2);
  assert.deepEqual(
    nextMeetingButtons([LONG_COVID, SICKLE, WOUNDS], null).map((b) => b.meeting_id),
    ["C02", "C26"]
  );
});

test("a next-meeting button resends the same question pinned to that meeting, with no waiver", () => {
  assert.deepEqual(nextMeetingRequest("How do you sleep?", "C26"), {
    question: "How do you sleep?",
    meeting_id: "C26",
    not_now: false,
  });
  assert.equal("ack_label" in nextMeetingRequest("How do you sleep?", "C26"), false);
});

test("Search all is offered only when it is the one way left to another meeting", () => {
  const buttons = nextMeetingButtons([SICKLE], "C02");
  // Pinned and next meetings offered: Search all would route to the closest
  // meeting, which is either the pinned one again or the first button.
  assert.equal(searchAllShown("C02", buttons), false);
  assert.equal(searchAllShown("C02", []), true);
  // Already searching all meetings: nothing to broaden.
  assert.equal(searchAllShown(null, []), false);
  assert.equal(searchAllShown(null, buttons), false);
});

test("a silent reply stays a valid answer with next meetings, good or malformed", () => {
  const silent = { status: "silent", message: "No one in this meeting spoke to that question." };
  assert.equal(isAnswer({ ...silent, next_meetings: [LONG_COVID, SICKLE] }), true);
  for (const bad of ["C02", 7, null, [null, "C02"], [{ meeting_id: 2 }], {}]) {
    assert.equal(isAnswer({ ...silent, next_meetings: bad }), true, JSON.stringify(bad));
  }
});

test("labels are ASCII", () => {
  for (const b of nextMeetingButtons([LONG_COVID, SICKLE], null)) {
    assert.match(b.label, /^[\x20-\x7e]+$/);
  }
});

test("the silent screen draws the next meetings and pins the deck to the one picked", () => {
  const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
  assert.match(page, /from "\.\.\/lib\/nextmeetings\.mjs"/);
  const start = page.indexOf('if (result.status === "silent")');
  const end = page.indexOf('if (result.status === "resting")');
  assert.ok(start >= 0 && end > start, "the silent branch comes before the resting branch");
  const silent = page.slice(start, end);
  assert.match(silent, /nextMeetingButtons\(\s*result\.next_meetings/);
  assert.match(silent, /\.map\(/);
  assert.match(silent, /setMeetingId\(\w+\.meeting_id\)/);
  assert.match(silent, /sendRequest\(\s*nextMeetingRequest\(/);
  // The deck turns to the tape, as a click on the deck does. sendRequest
  // clears spinTo first, so the spin is set after it.
  const send = silent.indexOf("sendRequest(nextMeetingRequest(");
  const spin = silent.search(/setSpinTo\(\w+\.meeting_id\)/);
  assert.ok(spin > send && send >= 0, "setSpinTo(<meeting>) comes after sendRequest");
  assert.match(silent, /searchAllShown\(/);
  assert.match(silent, /Search all meetings instead/);
});
