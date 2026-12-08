import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { springStep } from "./spring.mjs";

describe("springStep", () => {
  it("converges to target within 0.01 after 120 steps at 1/60 dt", () => {
    let x = 0, v = 0;
    for (let i = 0; i < 120; i++) {
      [x, v] = springStep(x, v, 1, 1 / 60);
    }
    assert.ok(Math.abs(x - 1) < 0.01, `x=${x} not within 0.01 of 1`);
  });

  it("never overshoots target (x never goes above 1)", () => {
    let x = 0, v = 0;
    for (let i = 0; i < 120; i++) {
      [x, v] = springStep(x, v, 1, 1 / 60);
      assert.ok(x <= 1, `x=${x} exceeded 1 at step ${i}`);
    }
  });

  it("springStep(1, 0, 1, 0.1) returns [1, 0]", () => {
    const [nx, nv] = springStep(1, 0, 1, 0.1);
    assert.ok(Math.abs(nx - 1) < 1e-12, `nx=${nx}`);
    assert.ok(Math.abs(nv - 0) < 1e-12, `nv=${nv}`);
  });
});
