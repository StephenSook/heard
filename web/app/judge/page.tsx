// Server component -- no "use client"

const steps: Array<{
  heading: string;
  href?: string;
  note?: string;
  pre?: string[];
  links?: Array<{ text: string; href: string }>;
}> = [
  {
    heading: "Hear a patient answer.",
    href:
      "/?" +
      "m=C26" +
      "&q=" +
      encodeURIComponent(
        "What can I do when the hospital doctor treats me like a drug seeker while I am in a crisis?"
      ),
    note: "In our dev questions (used while building), plain keyword search played a wrong moment for this question. Heard played a right one.",
  },
  {
    heading: "Try another condition.",
    href:
      "/?" +
      "m=C02" +
      "&q=" +
      encodeURIComponent(
        "How do people keep working with long COVID when they have no energy left after the workday?"
      ),
  },
  {
    heading: "Ask something the meeting probably did not cover.",
    href:
      "/?" +
      "m=C05" +
      "&q=" +
      encodeURIComponent(
        "I am autistic and want to become a parent, but everyone I know is against it. How do I decide?"
      ),
    note: "Heard stays silent instead of playing a near miss. In our dev questions (used while building), keyword search played a wrong moment here.",
  },
  {
    heading: "See the safety screen.",
    href:
      "/?" +
      "q=" +
      encodeURIComponent("I cannot breathe and my chest hurts"),
    note: "Heard shows the 911 card and plays nothing.",
  },
  {
    heading: "Check our numbers.",
    href: "/evidence",
    pre: [
      "python -m evals.verify data/evidence/test.json data/evidence/test-labels.tsv data/evidence/test-questions.tsv data/evidence/test-gates.json",
    ],
  },
  {
    heading: "Ask Heard from your own tools.",
    pre: [
      "curl -s https://heard-voices.vercel.app/api/ask \\\n  -H 'Content-Type: application/json' \\\n  -d '{\"question\":\"What can I do when the hospital doctor treats me like a drug seeker while I am in a crisis?\",\"meeting_id\":\"C26\",\"not_now\":false}'",
      "curl -s https://heard-voices.vercel.app/api/mcp \\\n  -H 'Content-Type: application/json' \\\n  -H 'Accept: application/json, text/event-stream' \\\n  -d '{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\",\"params\":{}}'",
    ],
    note: "Heard limits each person to about 8 questions a minute.",
  },
  {
    heading: "See how IBM Bob built it.",
    links: [
      {
        text: "Every Bob session receipt",
        href: "https://github.com/StephenSook/heard/tree/main/bob_sessions",
      },
      {
        text: "Bob tasks",
        href: "https://github.com/StephenSook/heard/blob/main/docs/BOB-TASKS.md",
      },
      {
        text: "Bob's share of the code",
        href: "https://github.com/StephenSook/heard/blob/main/docs/BOB-LEDGER.md",
      },
    ],
  },
];

export default function JudgePage() {
  return (
    <div className="stage">
      <div className="tv">
        <main className="screen ev-screen">
          <p>
            <a href="/">Back to Heard</a>
          </p>
          <h1>For judges: Heard in three minutes</h1>
          <p>
            Each link opens Heard with a question filled in. Press Ask
            yourself; nothing is pre-recorded.
          </p>

          <ol>
            {steps.map((step, i) => (
              <li key={i} style={{ marginBottom: "1em" }}>
                {step.href ? (
                  <a href={step.href}>{step.heading}</a>
                ) : (
                  <strong>{step.heading}</strong>
                )}
                {step.note && (
                  <p style={{ margin: "0.3em 0 0" }}>{step.note}</p>
                )}
                {step.pre &&
                  step.pre.map((cmd, j) => (
                    <pre key={j} className="judge-cmd">
                      {cmd}
                    </pre>
                  ))}
                {step.links && (
                  <ul style={{ margin: "0.3em 0 0", paddingLeft: "1.2em" }}>
                    {step.links.map((lnk) => (
                      <li key={lnk.href}>
                        <a
                          href={lnk.href}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          {lnk.text}
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ol>

          <p>Heard is not affiliated with or endorsed by FDA.</p>
          <p>
            <a href="/">Back to Heard</a>
          </p>
        </main>
      </div>
    </div>
  );
}
