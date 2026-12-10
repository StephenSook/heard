"use client";

import { useEffect, useState } from "react";
import { systemRows, splitTitle, formatP, excludedLabel } from "../../lib/evidence.mjs";
import { archiveLine } from "../../lib/backlabel.mjs";

// ---------------------------------------------------------------------------
// Types matching GET /api/evidence response
// ---------------------------------------------------------------------------

interface SystemStats {
  right: number;
  right_clip: number;
  honest_silence: number;
  wrong_clip: number;
  missed: number;
  false_card: number;
  error: number;
  interval95: [number, number];
}

interface McNemar {
  vs: string;
  b: number;
  c: number;
  p: number;
}

interface SplitData {
  split: string;
  n: number;
  systems: { engine: SystemStats; keyword: SystemStats; never: SystemStats };
  mcnemar: McNemar | null;
  excluded: Record<string, number>;
  recomputed_matches: boolean;
  problems: string[];
  changed_since_run: string[];
  added_since_run: string[];
  files: Record<string, { path: string; sha256: string }>;
  check_offline: string;
}

interface EvidenceOk {
  status: "ok";
  splits: Record<string, SplitData>;
  unavailable?: Array<{ split: string; reason: string }>;
}

interface EvidenceUnavailable {
  status: "unavailable";
}

type EvidenceResponse = EvidenceOk | EvidenceUnavailable;

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function SplitSection({ name, split }: { name: string; split: SplitData }) {
  const rows = systemRows(split);
  const heardRow = rows[0];

  const excludedEntries = Object.entries(split.excluded).filter(([, v]) => v > 0);

  return (
    <section className="ev-section">
      <h2>{splitTitle(name)}</h2>
      <p>
        Right clip or honest silence: {heardRow.right} of {split.n}.
        {name === "test" && (
          <>
            {" "}A meeting was picked for every test question.
            {" "}Heard played 61 clips: 30 right and 31 wrong. A wrong clip is still real audio from that meeting, never invented text.
          </>
        )}
        {name === "test-addendum" && (
          <>
            {" "}These 4 meetings joined Heard after the December 8 run. Their sealed test questions were run once, on December 9, scored the same way, on Heard as it stood that day.
          </>
        )}
      </p>
      <div className="ev-table-wrap">
        <table className="ev-table">
          <thead>
            <tr>
              <th>System</th>
              <th>Right</th>
              <th>95% range</th>
              <th>Wrong clip</th>
              <th>Missed</th>
              <th>Safety card by mistake</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.name}>
                <td>{row.name}</td>
                <td>{row.right}</td>
                <td>{row.interval}</td>
                <td>{row.wrong}</td>
                <td>{row.missed}</td>
                <td>{row.falseCard}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {split.mcnemar && (
        <p>
          Heard versus keyword search, exact McNemar test: {formatP(split.mcnemar.p)}.
        </p>
      )}

      {excludedEntries.length > 0 && (
        <ul className="ev-excluded">
          {excludedEntries.map(([kind, count]) => (
            <li key={kind}>{excludedLabel(kind, count)}</li>
          ))}
        </ul>
      )}

      <div className="ev-check">
        {split.recomputed_matches ? (
          <>
            <span className="ev-match" aria-label="match">
              <span className="ev-checkmark" aria-hidden="true" style={{ marginRight: "0.25em" }} />
              MATCH
            </span>{" "}
            Re-scored from the published files on the server: same numbers.
            {split.changed_since_run && split.changed_since_run.length > 0 && (
              <p className="ev-index-change">
                {"After this run, the index for " +
                  split.changed_since_run.join(", ") +
                  " was rebuilt to add patients the pipeline had missed." +
                  " No meeting's gate result changed." +
                  " These numbers were measured before that change."}
              </p>
            )}
            {split.added_since_run && split.added_since_run.length > 0 && (
              <p className="ev-index-change">
                {"Added after this run: " +
                  split.added_since_run.join(", ") +
                  ". Their questions were not part of this score."}
              </p>
            )}
          </>
        ) : (
          <>
            <span className="ev-mismatch">MISMATCH</span>
            {split.problems.length > 0 && (
              <ul className="ev-problems">
                {split.problems.map((p, i) => (
                  <li key={i}>{p}</li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------

interface Archive {
  meetings: number;
  hours: number;
  passages: number;
}

export default function EvidencePage() {
  const [data, setData] = useState<EvidenceResponse | null>(null);
  const [archive, setArchive] = useState<Archive | null>(null);

  useEffect(() => {
    fetch("/api/evidence")
      .then((r) => r.json())
      .then((d: EvidenceResponse) => setData(d))
      .catch(() => setData({ status: "unavailable" }));
  }, []);

  useEffect(() => {
    fetch("/api/meetings")
      .then((r) => r.json())
      .then((d) => setArchive(d.archive ?? null))
      .catch(() => {});
  }, []);

  if (!data) {
    return (
      <div className="stage">
        <div className="tv">
          <main className="screen ev-screen">
            <p>Loading</p>
          </main>
        </div>
      </div>
    );
  }

  if (data.status === "unavailable") {
    return (
      <div className="stage">
        <div className="tv">
          <main className="screen ev-screen">
            <p>The evidence check is not available right now.</p>
            <p>
              <a href="/">Back to Heard</a>
            </p>
          </main>
        </div>
      </div>
    );
  }

  const splits = data.splits;
  const hasTest = "test" in splits;
  const hasDev = "dev" in splits;
  const hasAddendum = "test-addendum" in splits;

  // Collect splits in a stable order: test first, then dev
  const splitOrder: Array<[string, SplitData]> = [];
  if (hasTest) splitOrder.push(["test", splits["test"]]);
  if (hasAddendum) splitOrder.push(["test-addendum", splits["test-addendum"]]);
  if (hasDev) splitOrder.push(["dev", splits["dev"]]);

  return (
    <div className="stage">
      <div className="tv">
        <main className="screen ev-screen">
          <p>
            <a href="/">Back to Heard</a>
          </p>
          <h1>How well does Heard do?</h1>

          {archive && <p className="scope crt">{archiveLine(archive)}</p>}

          {!hasTest && <p>Test questions: not scored yet.</p>}

          {hasTest && <SplitSection name="test" split={splits["test"]} />}
          {hasAddendum && <SplitSection name="test-addendum" split={splits["test-addendum"]} />}
          {!hasAddendum && (data.unavailable ?? []).some((u) => u.split === "test-addendum") && (
            <p>The December 9 addendum could not be re-scored right now, so it is not shown.</p>
          )}
          {hasDev && <SplitSection name="dev" split={splits["dev"]} />}

          {splitOrder.length > 0 && (
            <section className="ev-section">
              <h2>Check it yourself</h2>
              <p>From a clone of the source code, run:</p>
              {splitOrder.map(([sname, split]) => (
                <div key={sname}>
                  <p style={{ margin: "0.5em 0 0.2em" }}>{splitTitle(sname)}:</p>
                  <pre className="ev-pre">
                    <code>{split.check_offline}</code>
                  </pre>
                  <ul className="ev-files">
                    {Object.values(split.files).map((f) => (
                      <li key={f.path}>
                        <code>{f.path}</code>{" "}
                        <code className="ev-sha">{f.sha256}</code>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </section>
          )}

          <section className="ev-section">
            <h2>How the labels were made</h2>
            <p>
              Two AI readers from different model families (Claude and Codex) labeled every question on their own,
              blind to Heard&apos;s answers and to each other.
            </p>
            <p>
              Where they disagreed, a third AI model family (Gemini), blind to which reader was which, settled it:
              15 questions.
            </p>
            <p>
              The same third model checked 30 questions where the readers agreed: it confirmed 18, called 7 wrong
              and was unsure on 5. That check changed no label.
            </p>
            <p>
              Heard&apos;s builder then read all 107 scored labels against their clips and changed none. The raw
              labels from both readers are in the source code.
            </p>
          </section>

          <p>
            <a href="/">Back to Heard</a>
          </p>
        </main>
      </div>
    </div>
  );
}
