import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, dirname } from "node:path";
import { contrastRatio } from "./contrast.mjs";

test("contrastRatio: white on black is 21", () => {
  assert.ok(Math.abs(contrastRatio("#ffffff", "#000000") - 21) < 0.01);
});

test("contrastRatio: black on black is 1", () => {
  assert.equal(contrastRatio("#000000", "#000000"), 1);
});

test("contrastRatio: is symmetric", () => {
  const ab = contrastRatio("#ffffff", "#000000");
  const ba = contrastRatio("#000000", "#ffffff");
  assert.ok(Math.abs(ab - ba) < 0.0001);
});

test("tokens.css --text-* colors meet 7:1 against --screen (#111111)", () => {
  const cssPath = join(dirname(fileURLToPath(import.meta.url)), "../app/tokens.css");
  const css = readFileSync(cssPath, "utf8");
  const textTokens = css
    .split("\n")
    .filter((line) => /^  --text-[a-z-]+: #[0-9a-fA-F]{6};$/.test(line));
  assert.ok(textTokens.length >= 4, `expected at least 4 --text-* tokens, got ${textTokens.length}`);
  for (const line of textTokens) {
    const hex = line.match(/#[0-9a-fA-F]{6}/)[0];
    const ratio = contrastRatio(hex, "#111111");
    assert.ok(
      ratio >= 7.0,
      `${line.trim()} has contrast ${ratio.toFixed(2)} against #111111, need >= 7.0`
    );
  }
});
