import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const css = readFileSync(new URL("../app/tokens.css", import.meta.url), "utf8");

function rule(selector) {
  const i = css.indexOf(selector + " {");
  assert.ok(i >= 0, "missing rule " + selector);
  return css.slice(i, css.indexOf("}", i));
}

test("the phone meeting picker cannot grow past the card", () => {
  const r = rule(".meeting-picker-row select");
  assert.match(r, /min-width:\s*0/);
  assert.match(r, /max-width:\s*100%/);
  assert.match(r, /flex:\s*1 1 auto/);
});

test("the phone meeting picker is a full-size tap target and does not trigger iOS zoom", () => {
  const r = rule(".meeting-picker-row select");
  assert.match(r, /min-height:\s*48px/);
  assert.match(r, /font-size:\s*16px/);
});

test("the meeting length and the report link keep their gap", () => {
  const r = rule(".scope-meta");
  assert.match(r, /display:\s*inline-flex/);
  assert.match(r, /flex-wrap:\s*wrap/);
  assert.match(r, /gap:\s*0 1em/);
});
