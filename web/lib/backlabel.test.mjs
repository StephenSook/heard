import { test } from "node:test";
import assert from "node:assert/strict";
import { formatLength, reportLink, archiveLine } from "./backlabel.mjs";

// formatLength
test("formatLength null gives empty string", () => {
  assert.equal(formatLength(null), "");
});

test("formatLength 0 gives empty string", () => {
  assert.equal(formatLength(0), "");
});

test("formatLength under an hour", () => {
  assert.equal(formatLength(52 * 60), "52 min");
});

test("formatLength over an hour", () => {
  assert.equal(formatLength(5 * 3600 + 14 * 60), "5 h 14 min");
});

// reportLink
test("reportLink null meeting gives null", () => {
  assert.equal(reportLink(null), null);
});

test("reportLink no report_url gives null", () => {
  assert.equal(reportLink({ meeting_id: "x" }), null);
});

test("reportLink with report_url, no archive", () => {
  const link = reportLink({ report_url: "https://example.com/report.pdf", report_source: null });
  assert.deepEqual(link, { href: "https://example.com/report.pdf", text: "FDA Voice of the Patient report" });
});

test("reportLink with report_source archive appends suffix", () => {
  const link = reportLink({ report_url: "https://example.com/report.pdf", report_source: "archive" });
  assert.deepEqual(link, {
    href: "https://example.com/report.pdf",
    text: "FDA Voice of the Patient report (Internet Archive copy)",
  });
});

// archiveLine
test("archiveLine null gives empty string", () => {
  assert.equal(archiveLine(null), "");
});

test("archiveLine formats with comma thousands separator", () => {
  assert.equal(archiveLine({ meetings: 20, hours: 93.8, passages: 7042 }),
    "20 FDA meetings, 93.8 hours, 7,042 passages");
});
