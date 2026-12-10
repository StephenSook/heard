// Server component -- no "use client"
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Privacy and terms - Heard",
};

export default function PrivacyPage() {
  return (
    <div className="stage">
      <div className="tv">
        <main className="screen ev-screen">
          <p>
            <a href="/">Back to Heard</a>
          </p>
          <h1>Privacy and terms</h1>

          <h2>What happens to your question</h2>
          <ul>
            <li>Heard has no accounts and no sign-in.</li>
            <li>
              Your question goes to Heard's server. Heard's code does not save
              it to a database or write it to a log.
            </li>
            <li>
              To find a clip, the server sends your question and a few passages
              from FDA's public meeting transcripts to IBM Granite 4.2 8B.
              OpenRouter runs it on CoreWeave, and Heard's request requires zero
              data retention and turns data collection off.
            </li>
            <li>
              If you tap Ask out loud (desktop browsers with WebGPU), IBM
              Granite Speech 5.0 turns your voice into words on your own
              computer. The audio is never sent anywhere. The speech model and
              its code load from IBM's own page on Hugging Face.
            </li>
            <li>
              To limit how many questions one person can send per minute, the
              server holds your internet address in memory for a short time.
              Heard&apos;s code never saves it.
            </li>
            <li>
              In the iPhone and Android apps, the first safety check runs on
              the phone and sends nothing.
            </li>
          </ul>

          <h2>The videos</h2>
          <ul>
            <li>
              Clips play in YouTube's own embedded player, from FDA's YouTube
              channel. Heard uses YouTube API Services.
            </li>
            <li>
              By playing a clip you agree to the YouTube Terms of Service:{" "}
              <a
                href="https://www.youtube.com/t/terms"
                target="_blank"
                rel="noopener noreferrer"
              >
                https://www.youtube.com/t/terms
              </a>
            </li>
            <li>
              YouTube may set cookies and collect data when the player loads.
              Google's Privacy Policy covers that:{" "}
              <a
                href="https://policies.google.com/privacy"
                target="_blank"
                rel="noopener noreferrer"
              >
                https://policies.google.com/privacy
              </a>
            </li>
            <li>Heard never downloads, saves or changes the videos.</li>
          </ul>

          <h2>What Heard is not</h2>
          <ul>
            <li>
              Not medical advice. Talk to your own care team before you change
              anything.
            </li>
            <li>
              In an emergency, dial 911. To reach the 988 Suicide and Crisis
              Lifeline, call or text 988.
            </li>
            <li>Not affiliated with or endorsed by FDA.</li>
          </ul>

          <h2>Removing a clip</h2>
          <ul>
            <li>
              If you spoke at one of these meetings, or you are family or a
              caregiver of someone who did, use "Ask to remove this clip" under
              the clip, on this website or in the iPhone or Android app. It opens a public
              GitHub issue; you do not need to say who you are on it. A free
              GitHub account is needed. Heard
              removes the clip within 7 days, and a removed clip never plays again.
            </li>
          </ul>

          <h2>Your choices</h2>
          <ul>
            <li>
              The only thing Heard saves on your device is your Reduce effects
              choice. There is nothing else to delete or download.
            </li>
            <li>
              In the iPhone app, tap Withdraw consent at the bottom of the
              screen. The first screen comes back, and the app sends nothing
              until you agree again. On the website, stop asking questions;
              nothing else is stored.
            </li>
            <li>
              Questions, problems or privacy requests: open an issue on GitHub
              at{" "}
              <a
                href="https://github.com/StephenSook/heard/issues/new/choose"
                target="_blank"
                rel="noopener noreferrer"
              >
                github.com/StephenSook/heard/issues
              </a>
              .
            </li>
          </ul>

          <p>
            <a href="/">Back to Heard</a>
          </p>
          <p>
            <a href="/support">Help</a>
          </p>
        </main>
      </div>
    </div>
  );
}
