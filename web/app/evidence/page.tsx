"use client";

import { useEffect, useState } from "react";
import { percent, systemRows, splitTitle } from "../../lib/evidence.mjs";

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
  files: Record<string, { path: string; sha256: string }>;
  check_offline: string;
}

interface EvidenceOk {
  status: "ok";
  splits: Record<string, SplitData>;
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
          Heard versus keyword search, exact McNemar test: p ={" "}
          {split.mcnemar.p.toFixed(3)}.
        </p>
      )}

      {excludedEntries.length > 0 && (
        <ul className="ev-excluded">
          {excludedEntries.map(([kind, count]) => (
            <li key={kind}>
              Left out: {kind} {count}
            </li>
          ))}
        </ul>
      )}

      <div className="ev-check">
        {split.recomputed_matches ? (
          <>
            <span className="ev-match" aria-label="match">
              <span className="ev-checkmark" aria-hidden="true" />
              MATCH
            </span>{" "}
            Re-scored from the published files on the server: same numbers.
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

export default function EvidencePage() {
  const [data, setData] = useState<EvidenceResponse | null>(null);

  useEffect(() => {
    fetch("/api/evidence")
      .then((r) => r.json())
      .then((d: EvidenceResponse) => setData(d))
      .catch(() => setData({ status: "unavailable" }));
  }, []);

  if (!data) {
    return (
      <div className="stage">
        <div className="tv">
          <div className="screen ev-screen">
            <p>Loading</p>
          </div>
        </div>
      </div>
    );
  }

  if (data.status === "unavailable") {
    return (
      <div className="stage">
        <div className="tv">
          <div className="screen ev-screen">
            <p>The evidence check is not available right now.</p>
            <p>
              <a href="/">Back to Heard</a>
            </p>
          </div>
        </div>
      </div>
    );
  }

  const splits = data.splits;
  const hasTest = "test" in splits;
  const hasDev = "dev" in splits;
  const devSplit = hasDev ? splits["dev"] : null;

  // Collect file entries from dev split (or first available)
  const anyKey = hasTest ? "test" : hasDev ? "dev" : null;
  const fileSplit = anyKey ? splits[anyKey] : null;

  return (
    <div className="stage">
      <div className="tv">
        <div className="screen ev-screen">
          <h1>How well does Heard do?</h1>

          {!hasTest && <p>Test questions: not scored yet.</p>}

          {hasTest && <SplitSection name="test" split={splits["test"]} />}
          {hasDev && <SplitSection name="dev" split={splits["dev"]} />}

          {devSplit && (
            <section className="ev-section">
              <h2>Check it yourself</h2>
              <p>From a clone of the source code, run:</p>
              <pre className="ev-pre">
                <code>{devSplit.check_offline}</code>
              </pre>
              <ul className="ev-files">
                {Object.values(devSplit.files).map((f) => (
                  <li key={f.path}>
                    <code>{f.path}</code>{" "}
                    <code className="ev-sha">{f.sha256}</code>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {!devSplit && fileSplit && (
            <section className="ev-section">
              <h2>Check it yourself</h2>
              <p>From a clone of the source code, run:</p>
              <pre className="ev-pre">
                <code>{fileSplit.check_offline}</code>
              </pre>
              <ul className="ev-files">
                {Object.values(fileSplit.files).map((f) => (
                  <li key={f.path}>
                    <code>{f.path}</code>{" "}
                    <code className="ev-sha">{f.sha256}</code>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <p>
            <a href="/">Back to Heard</a>
          </p>
        </div>
      </div>
    </div>
  );
}
