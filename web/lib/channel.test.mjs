import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { relativeLuminance, CHANNEL_FRAMES } from "./channel.mjs";

describe("relativeLuminance", () => {
  it("returns 0 for #000000", () => {
    assert.ok(Math.abs(relativeLuminance("#000000") - 0) < 1e-9);
  });

  it("returns 1 for #ffffff", () => {
    assert.ok(Math.abs(relativeLuminance("#ffffff") - 1) < 1e-9);
  });
});

describe("CHANNEL_FRAMES", () => {
  it("luminance step from #111111 to first frame is less than 0.10", () => {
    const base = relativeLuminance("#111111");
    const first = relativeLuminance(CHANNEL_FRAMES[0]);
    assert.ok(Math.abs(first - base) < 0.10, "step from #111111 to first frame >= 0.10");
  });

  it("luminance step between neighbouring frames is less than 0.10", () => {
    for (let i = 0; i < CHANNEL_FRAMES.length - 1; i++) {
      const a = relativeLuminance(CHANNEL_FRAMES[i]);
      const b = relativeLuminance(CHANNEL_FRAMES[i + 1]);
      assert.ok(
        Math.abs(b - a) < 0.10,
        "luminance step between frame " + i + " and " + (i + 1) + " >= 0.10"
      );
    }
  });

  it("no frame has red channel larger than both green and blue", () => {
    for (const frame of CHANNEL_FRAMES) {
      const r = parseInt(frame.slice(1, 3), 16);
      const g = parseInt(frame.slice(3, 5), 16);
      const b = parseInt(frame.slice(5, 7), 16);
      assert.ok(
        !(r > g && r > b),
        "frame " + frame + " has red channel larger than both green and blue"
      );
    }
  });
});
