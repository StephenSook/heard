import { test } from "node:test";
import assert from "node:assert/strict";
import { printCard } from "./printcard.mjs";

const BASE = {
  question: "How did it feel during treatment?",
  words: ["It", "was", "really", "hard,", "but", "I", "kept", "going."],
  label: "One person's experience. Some Meeting, 2022, transcript page 5, line 12",
  videoId: "abc123",
  startSecond: 60,
  sourceUrl: "https://www.fda.gov/transcript.pdf",
  shareUrl: "https://heard.example.com/m/C26-1-2-3",
};

test("words joined with single spaces, punctuation kept", () => {
  const { quote } = printCard(BASE);
  assert.equal(quote, "It was really hard, but I kept going.");
});

test("empty question string gives null", () => {
  const { question } = printCard({ ...BASE, question: "   " });
  assert.equal(question, null);
});

test("missing question (undefined) gives null", () => {
  const { question } = printCard({ ...BASE, question: undefined });
  assert.equal(question, null);
});

test("start 12.9 gives t=12s in YouTube URL", () => {
  const { links } = printCard({ ...BASE, startSecond: 12.9 });
  const ytLink = links.find((l) => l.text === "Watch this moment");
  assert.ok(ytLink, "Watch this moment link present");
  assert.ok(ytLink.url.endsWith("&t=12s"), "URL ends with &t=12s, got: " + ytLink.url);
});

test("missing sourceUrl drops FDA transcript link only", () => {
  const { links } = printCard({ ...BASE, sourceUrl: null });
  const texts = links.map((l) => l.text);
  assert.ok(!texts.includes("FDA transcript"), "FDA transcript link absent");
  assert.ok(texts.includes("Watch this moment"), "Watch this moment link present");
  assert.ok(texts.includes("This clip on Heard"), "This clip on Heard link present");
});

test("non-empty question is trimmed and returned", () => {
  const { question } = printCard({ ...BASE, question: "  my question  " });
  assert.equal(question, "my question");
});

test("label returned unchanged", () => {
  const { label } = printCard(BASE);
  assert.equal(label, BASE.label);
});

test("all three links present when all urls provided", () => {
  const { links } = printCard(BASE);
  assert.equal(links.length, 3);
  assert.equal(links[0].text, "Watch this moment");
  assert.equal(links[1].text, "FDA transcript");
  assert.equal(links[2].text, "This clip on Heard");
});
