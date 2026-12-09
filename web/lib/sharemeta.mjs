// web/lib/sharemeta.mjs -- link previews for shared moments (/m/<clip id>).
// ASCII only: no em dashes, no curly quotes, no ellipsis character.

// Apps that fetch a link to draw a preview card and do not run JavaScript.
// People's browsers never match, so they keep the instant redirect.
const PREVIEW_BOT_RE =
  /facebookexternalhit|Facebot|Twitterbot|Slackbot|Discordbot|WhatsApp|LinkedInBot|SkypeUriPreview|TelegramBot|redditbot|Applebot|bitlybot|vkShare|quora link preview|Iframely|Embedly|Pinterest|Mastodon|Bluesky|Google-PageRenderer/i;

export const SHARE_DESCRIPTION =
  "Hear a patient's own words from a public FDA meeting, at the moment they said them.";

export function isPreviewBot(userAgent) {
  return typeof userAgent === "string" && PREVIEW_BOT_RE.test(userAgent);
}

// "One person's experience. <meeting>, <date>, transcript page X, line Y"
//   -> "One person's experience: <meeting>, <date>"
const LABEL_RE = /^One person's experience\. (.+), transcript page \d+, line \d+$/;

export function shareTitle(label) {
  if (typeof label !== "string") return null;
  const m = LABEL_RE.exec(label.trim());
  return m ? "One person's experience: " + m[1] : null;
}
