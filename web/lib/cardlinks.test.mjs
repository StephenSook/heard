import { strict as assert } from "node:assert";
import { describe, it } from "node:test";
import { hrefForLine } from "./cardlinks.mjs";

describe("hrefForLine", () => {
  it("Call: 988 gives tel:988", () => {
    assert.equal(hrefForLine("Call: 988", []), "tel:988");
  });

  it("Call: followed by any digits gives tel: plus those digits", () => {
    assert.equal(hrefForLine("Call: 1800222222", []), "tel:1800222222");
  });

  it("Text: 988 gives sms:988", () => {
    assert.equal(hrefForLine("Text: 988", []), "sms:988");
  });

  it("Text: followed by any digits gives sms: plus those digits", () => {
    assert.equal(hrefForLine("Text: 741741", []), "sms:741741");
  });

  it("Chat gives first link containing chat", () => {
    assert.equal(
      hrefForLine("Chat", ["https://example.com/chat"]),
      "https://example.com/chat"
    );
  });

  it("Chat with no chat link gives null", () => {
    assert.equal(hrefForLine("Chat", []), null);
  });

  it("Chat with links but none containing chat gives null", () => {
    assert.equal(hrefForLine("Chat", ["https://example.com/help"]), null);
  });

  it("line containing dial 911 (lowercase) gives tel:911", () => {
    assert.equal(hrefForLine("Please dial 911 immediately.", []), "tel:911");
  });

  it("line containing Dial 911 (mixed case) gives tel:911", () => {
    assert.equal(hrefForLine("Dial 911 now.", []), "tel:911");
  });

  it("unrelated line gives null", () => {
    assert.equal(
      hrefForLine("Ask your care team before you change a medicine.", []),
      null
    );
  });
});
