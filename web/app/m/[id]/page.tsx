import type { Metadata } from "next";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { isClipId } from "../../../lib/share.mjs";
import { apiOrigin, isPreviewBot, shareTitle, SHARE_DESCRIPTION } from "../../../lib/sharemeta.mjs";

interface Props {
  params: Promise<{ id: string }>;
}

// The clip's label from Heard's own API, or null. Only link preview bots reach this.
// The origin comes from the deployment, never from a request header, and a
// redirect counts as a failure, so this fetch cannot be sent to another server.
// 8 s covers a cold API start (measured 4.2 s); a timeout falls back to the generic card.
async function clipLabel(id: string): Promise<string | null> {
  const origin = apiOrigin({
    NODE_ENV: process.env.NODE_ENV,
    VERCEL_ENV: process.env.VERCEL_ENV,
    VERCEL_URL: process.env.VERCEL_URL,
  });
  if (!origin) return null;
  try {
    const res = await fetch(`${origin}/api/clip/${encodeURIComponent(id)}`, {
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) return null;
    const data = await res.json();
    return data?.status === "play" && typeof data.label === "string" ? data.label : null;
  } catch {
    return null;
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params;
  const userAgent = (await headers()).get("user-agent");
  if (!isClipId(id) || !isPreviewBot(userAgent)) return {};
  const title = shareTitle(await clipLabel(id));
  if (!title) return {};
  return {
    title,
    description: SHARE_DESCRIPTION,
    openGraph: {
      title,
      description: SHARE_DESCRIPTION,
      url: "/m/" + id,
      siteName: "Heard",
      type: "website",
      images: ["/opengraph-image.png"],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description: SHARE_DESCRIPTION,
      images: ["/twitter-image.png"],
    },
  };
}

export default async function SharePage({ params }: Props) {
  const { id } = await params;
  if (isClipId(id)) {
    // Link preview apps get this page and its title; people go straight to the moment.
    if (!isPreviewBot((await headers()).get("user-agent"))) {
      redirect("/?clip=" + encodeURIComponent(id));
    }
    return (
      <main style={{ padding: "2rem" }}>
        <p><a href={"/?clip=" + encodeURIComponent(id)}>Open this moment in Heard</a></p>
      </main>
    );
  }
  return (
    <main style={{ padding: "2rem" }}>
      <p>That link is not a Heard clip.</p>
      <p><a href="/">Go to Heard</a></p>
    </main>
  );
}
