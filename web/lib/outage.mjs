// web/lib/outage.mjs -- strings shown when Heard cannot check questions.
// ASCII only: no em dashes, no curly quotes, no ellipsis character.

export const OUTAGE_HEADING =
  "Heard can't check questions right now, so it isn't playing any clips. If you need help now:";

// The heading shown above a safety card, or null. Only the UNAVAILABLE card gets one:
// it explains why a normal question got crisis lines instead of a clip.
export function cardHeading(label) {
  return label === "UNAVAILABLE" ? OUTAGE_HEADING : null;
}
