import { useState } from "react";
import {
  analyseLibrary,
  isRejection,
  parseLibrary,
  type LibraryAnalysis,
  type LibraryResult,
} from "./mrna-library";

/**
 * Layer 1 of the professor's prioritization, over a library that was already
 * evaluated elsewhere: pool, dedupe by strand, global Pareto on the three
 * axes, then one pick per naturalness decile.
 *
 * It takes a file rather than a campaign because Codonscope is not reachable
 * yet. This is the same code path a real round will call once it is.
 */

function count(analysis: LibraryAnalysis, key: "records" | "front") {
  return Object.values(analysis.composition).reduce((total, entry) => total + entry[key], 0);
}

export function LibraryPanel() {
  const [result, setResult] = useState<LibraryResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState("");

  async function onFile(file: File | undefined) {
    if (!file) return;
    setName(file.name);
    setResult(null);
    setBusy(true);
    const parsed = parseLibrary(await file.text());
    if ("error" in parsed) {
      setResult({ status: "library_rejected", reason: parsed.error });
      setBusy(false);
      return;
    }
    setResult(await analyseLibrary(parsed));
    setBusy(false);
  }

  const analysis = result && !isRejection(result) ? result : null;

  return (
    <section className="mrna-panel" aria-labelledby="mrna-library-heading">
      <h2 id="mrna-library-heading">Pool and prioritize an evaluated library</h2>
      <p className="mrna-note">
        An evaluated library, as <code>codonscope evaluate</code> writes it (one JSON object per
        line) or as a published JSON list. Every record needs naturalness, TE and half-life; all
        three are maximised. Nothing is stored and no design is approved here.
      </p>

      <label htmlFor="mrna-library-file">
        Evaluated library
        <input
          id="mrna-library-file"
          type="file"
          accept=".json,.jsonl,application/json"
          onChange={(event) => void onFile(event.target.files?.[0])}
        />
      </label>
      {name === "" ? null : <p className="mrna-count">{name}</p>}
      {busy ? <p className="mrna-note">Pooling&hellip;</p> : null}

      {result && isRejection(result) ? (
        <p className="mrna-invalid" role="alert">
          Refused: {result.reason}
        </p>
      ) : null}

      {analysis ? (
        <>
          <dl className="mrna-facts">
            <div>
              <dt>Records</dt>
              <dd>{analysis.records}</dd>
            </div>
            <div>
              <dt>Duplicate strands dropped</dt>
              <dd>
                {analysis.strands_available
                  ? analysis.duplicates_dropped
                  : "not possible — no strands"}
              </dd>
            </div>
            <div>
              <dt>On the front</dt>
              <dd>{analysis.front}</dd>
            </div>
          </dl>

          <h3>What each strategy contributed</h3>
          <table className="mrna-table">
            <thead>
              <tr>
                <th scope="col">Strategy</th>
                <th scope="col">Records</th>
                <th scope="col">On the front</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(analysis.composition)
                .sort(([, a], [, b]) => b.front - a.front || b.records - a.records)
                .map(([strategy, entry]) => (
                  <tr key={strategy}>
                    <th scope="row">{strategy}</th>
                    <td>{entry.records}</td>
                    <td>{entry.front}</td>
                  </tr>
                ))}
              <tr className="mrna-total">
                <th scope="row">total</th>
                <td>{count(analysis, "records")}</td>
                <td>{count(analysis, "front")}</td>
              </tr>
            </tbody>
          </table>

          <h3>The front, by axis</h3>
          <dl className="mrna-facts">
            {Object.entries(analysis.ranges).map(([axis, [low, high]]) => (
              <div key={axis}>
                <dt>{axis}</dt>
                <dd>
                  {low.toFixed(4)} &ndash; {high.toFixed(4)}
                </dd>
              </div>
            ))}
          </dl>

          <h3>One design per naturalness decile</h3>
          <p className="mrna-note">
            Bins are equal counts of the front, not equal slices of the naturalness range, so a
            dense region gets no more picks than a sparse one.{" "}
            {analysis.strands_available
              ? "Strands are present, so distance decided inside each bin."
              : "This library carries no strands, so the pick inside each bin could only be the design nearest the bin median. His own picks also maximise nucleotide distance, which cannot be reproduced from metrics alone."}
          </p>
          <table className="mrna-table">
            <thead>
              <tr>
                <th scope="col">Bin</th>
                <th scope="col">n</th>
                <th scope="col">Naturalness range</th>
                <th scope="col">Pick</th>
                <th scope="col">nat</th>
                <th scope="col">TE</th>
                <th scope="col">half-life</th>
                <th scope="col">by distance</th>
              </tr>
            </thead>
            <tbody>
              {analysis.bins.map((bin) => (
                <tr key={bin.index}>
                  <th scope="row">{bin.index}</th>
                  <td>{bin.count}</td>
                  <td>
                    {bin.naturalness_low.toFixed(4)} &ndash; {bin.naturalness_high.toFixed(4)}
                  </td>
                  <td>{bin.design.label || bin.design.strategy || "—"}</td>
                  <td>{bin.design.naturalness.toFixed(4)}</td>
                  <td>{bin.design.te_mean.toFixed(4)}</td>
                  <td>{bin.design.half_life_h.toFixed(2)}</td>
                  <td>{bin.pick_by_distance ? "yes" : "no"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
    </section>
  );
}
