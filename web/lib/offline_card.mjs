// UNAVAILABLE_CARD -- shown when the web cannot reach Heard's server.
// Values must stay identical to cards.UNAVAILABLE in data/safety_rules.json.
export const UNAVAILABLE_CARD = Object.freeze({
  label: "UNAVAILABLE",
  play: false,
  lines: Object.freeze([
    "In an emergency, dial 911 from your phone immediately.",
    "Call: 988",
    "Text: 988",
    "Chat",
    "Using the 988 Lifeline is free. When you call, text, or chat the 988 Lifeline, your conversation is confidential.",
  ]),
  links: Object.freeze([
    "https://988lifeline.org/chat/",
  ]),
});
