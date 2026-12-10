// Server component -- no "use client"
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import { IOS_APP_STORE, IOS_LOOKUP, isLiveOnAppStore } from "../../../lib/getlinks.mjs";

export const metadata: Metadata = {
  title: "Heard for iPhone - Heard",
};

// True once Apple's public lookup lists the app (cached 15 minutes). Any
// failure means "not yet", so this page keeps showing the review notice.
async function appIsLive(): Promise<boolean> {
  try {
    const res = await fetch(IOS_LOOKUP, {
      next: { revalidate: 900 },
      signal: AbortSignal.timeout(4000),
    });
    if (!res.ok) return false;
    return isLiveOnAppStore(await res.json());
  } catch {
    return false;
  }
}

export default async function GetIosPage() {
  await connection();
  if (await appIsLive()) redirect(IOS_APP_STORE);
  return (
    <div className="stage">
      <div className="tv">
        <main className="screen ev-screen">
          <h1>Heard for iPhone</h1>

          <p>
            The iPhone app is in App Store review right now. This page will
            send you to the App Store as soon as Apple approves it.
          </p>

          <p>
            You can use Heard today in any browser, on your phone or computer.
          </p>

          <p>
            <a href="/">Open Heard</a>
          </p>

          <p>
            On Android? <a href="/get/android">Get the Android app</a>.
          </p>

          <p>Not affiliated with or endorsed by FDA.</p>
        </main>
      </div>
    </div>
  );
}
