import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { UNAVAILABLE_CARD } from "./offline_card.mjs";

const rules = JSON.parse(
  readFileSync(new URL("../../data/safety_rules.json", import.meta.url), "utf8")
);

test("UNAVAILABLE_CARD deep-equals cards.UNAVAILABLE", () => {
  assert.deepEqual(
    { label: "UNAVAILABLE", play: false, ...rules.cards.UNAVAILABLE },
    { label: UNAVAILABLE_CARD.label, play: UNAVAILABLE_CARD.play, lines: [...UNAVAILABLE_CARD.lines], links: [...UNAVAILABLE_CARD.links] }
  );
});

test("UNAVAILABLE_CARD is frozen", () => {
  assert.ok(Object.isFrozen(UNAVAILABLE_CARD));
});
