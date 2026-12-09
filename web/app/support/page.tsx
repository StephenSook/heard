// Server component -- no "use client"
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Help - Heard",
};

export default function SupportPage() {
  return (
    <div className="stage">
      <div className="tv">
        <main className="screen ev-screen">
          <p>
            <a href="/">Back to Heard</a>
          </p>
          <h1>Help</h1>

          <p>
            Heard plays the matching moment a real patient or caregiver answered a
            health question at a public FDA patient meeting, or tells you
            honestly when it can't find one.
          </p>

          <h2>How to use it</h2>
          <ul>
            <li>Type a question in your own words and tap Ask.</li>
            <li>
              Pick a meeting first if you want one condition only.
            </li>
            <li>
              Heard plays the matching moment, with the FDA transcript page and line.
            </li>
            <li>
              If Heard can't find a clear answer at the meetings, it says so
              instead of guessing.
            </li>
          </ul>

          <h2>Not medical advice</h2>
          <p>
            Heard shares what people said. Talk to your own care team before
            you change anything.
          </p>

          <h2>If you are in crisis</h2>
          <ul>
            <li>
              Call or text{" "}
              <a href="tel:988">988</a> (Suicide and Crisis Lifeline).
            </li>
            <li>
              In an emergency, dial{" "}
              <a href="tel:911">911</a>.
            </li>
          </ul>

          <h2>Contact</h2>
          <ul>
            <li>
              Questions or problems:{" "}
              <a
                href="https://github.com/StephenSook/heard/issues/new/choose"
                target="_blank"
                rel="noopener noreferrer"
              >
                open an issue on GitHub
              </a>
              .
            </li>
            <li>Ask to remove a clip: use the link under the clip.</li>
            <li>
              <a href="/privacy">Privacy and terms</a>
            </li>
          </ul>

          <p>Not affiliated with or endorsed by FDA.</p>

          <p>
            <a href="/">Back to Heard</a>
          </p>
        </main>
      </div>
    </div>
  );
}
