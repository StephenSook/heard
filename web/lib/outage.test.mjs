import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { OUTAGE_HEADING, cardHeading } from "./outage.mjs";

test("cardHeading explains the UNAVAILABLE card", () => {
  assert.equal(cardHeading("UNAVAILABLE"), OUTAGE_HEADING);
});

test("cardHeading adds nothing to real safety cards", () => {
  for (const label of ["MEDICAL_EMERGENCY", "SELF_HARM", "DOSE_OR_MED_CHANGE", "IDENTITY"]) {
    assert.equal(cardHeading(label), null, label);
  }
});

test("OUTAGE_HEADING is ASCII", () => {
  assert.match(OUTAGE_HEADING, /^[\x20-\x7e]+$/);
});

test("the answer area renders the heading above the card lines", () => {
  const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
  assert.match(page, /import \{ cardHeading \} from "\.\.\/lib\/outage\.mjs"/);
  assert.match(page, /const heading = cardHeading\(card\.label\)/);
});
