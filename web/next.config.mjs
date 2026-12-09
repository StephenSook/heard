import htmlBots from "next/dist/shared/lib/router/utils/html-bots.js";
import { asrRedirects } from "./lib/asr.mjs";
import { getRedirects } from "./lib/getlinks.mjs";
import { withPreviewBots } from "./lib/sharemeta.mjs";

/** @type {import('next').NextConfig} */
const nextConfig = {
  agentRules: false,
  // Link preview apps that read only <head> get the share title there, not
  // streamed after it. Next's own default list is kept in full.
  htmlLimitedBots: withPreviewBots(htmlBots.HTML_LIMITED_BOT_UA_RE),
  experimental: {
    agentUpgrade: false,
  },
  allowedDevOrigins: ["127.0.0.1"],
  async redirects() {
    return [...asrRedirects(), ...getRedirects()];
  },
  async rewrites() {
    if (process.env.NODE_ENV === "development") {
      return [
        {
          source: "/api/:path*",
          destination: "http://127.0.0.1:8000/api/:path*",
        },
      ];
    }
    return [];
  },
};

export default nextConfig;
