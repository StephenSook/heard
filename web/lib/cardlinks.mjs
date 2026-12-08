// cardlinks.mjs -- map a safety-card line to a URI, or null.
// No imports. Plain ES module.

/**
 * @param {string} line   -- one line of text from the safety card
 * @param {string[]} links -- the links array from the card response
 * @returns {string|null}
 */
export function hrefForLine(line, links) {
  // "Call: <digits>" -> tel:<digits>
  const callMatch = line.match(/^Call:\s*(\d+)$/);
  if (callMatch) return "tel:" + callMatch[1];

  // "Text: <digits>" -> sms:<digits>
  const textMatch = line.match(/^Text:\s*(\d+)$/);
  if (textMatch) return "sms:" + textMatch[1];

  // "Chat" -> first link containing "chat", or null
  if (line === "Chat") {
    const chatLink = links.find((l) => l.includes("chat"));
    return chatLink ?? null;
  }

  // any line containing "dial 911" (case-insensitive) -> tel:911
  if (/dial 911/i.test(line)) return "tel:911";

  return null;
}
