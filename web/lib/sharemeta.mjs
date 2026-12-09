// web/lib/sharemeta.mjs -- link previews for shared moments (/m/<clip id>).
// ASCII only: no em dashes, no curly quotes, no ellipsis character.

// Apps that fetch a link to draw a preview card and do not run JavaScript.
// People's browsers never match, so they keep the instant redirect.
export const PREVIEW_BOT_RE =
  /facebookexternalhit|Facebot|Twitterbot|Slackbot|Discordbot|WhatsApp|LinkedInBot|SkypeUriPreview|TelegramBot|redditbot|Applebot|bitlybot|vkShare|quora link preview|Iframely|Embedly|Pinterest|Mastodon|Bluesky|Google-PageRenderer/i;

export const SHARE_DESCRIPTION =
  "Hear a speaker's own words from a public FDA patient meeting, at the moment they said them.";

export function isPreviewBot(userAgent) {
  return typeof userAgent === "string" && PREVIEW_BOT_RE.test(userAgent);
}

// next.config htmlLimitedBots: Next's own default list plus every preview bot
// above, so each of them gets the title in <head> (blocking metadata), not
// streamed after it. Next keeps only the source and adds the "i" flag itself.
export function withPreviewBots(nextDefault) {
  return new RegExp(nextDefault.source + "|" + PREVIEW_BOT_RE.source, "i");
}

const PRODUCTION_ORIGIN = "https://heard-voices.vercel.app";
const DEV_API_ORIGIN = "http://127.0.0.1:8000";
const DEPLOYMENT_HOST_RE = /^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$/i;

// Where the share page asks Heard's API for a clip label. Chosen from the
// deployment's own environment, never from a request header: a forged Host or
// X-Forwarded-Host would send this server-side fetch to someone else's server.
// null means make no fetch (the generic preview card).
export function apiOrigin(env) {
  if (env.NODE_ENV === "development") return DEV_API_ORIGIN;
  if (env.VERCEL_ENV === "preview") {
    const host = env.VERCEL_URL;
    return typeof host === "string" && DEPLOYMENT_HOST_RE.test(host) ? "https://" + host : null;
  }
  return PRODUCTION_ORIGIN;
}

// "One person's experience. <meeting>, <date>, transcript page X, line Y"
//   -> "One person's experience: <meeting>, <date>"
const LABEL_RE = /^One person's experience\. (.+), transcript page \d+, line \d+$/;

export function shareTitle(label) {
  if (typeof label !== "string") return null;
  const m = LABEL_RE.exec(label.trim());
  return m ? "One person's experience: " + m[1] : null;
}
