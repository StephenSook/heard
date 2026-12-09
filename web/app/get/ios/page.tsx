// Server component -- no "use client"
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Heard for iPhone - Heard",
};

export default function GetIosPage() {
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
