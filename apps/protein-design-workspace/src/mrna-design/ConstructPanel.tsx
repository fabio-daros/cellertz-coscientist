import { useState } from "react";
import {
  type ConstructBlock,
  type ConstructReport,
  type ConstructResult,
  checkLabel,
  isRejection,
  orderedChecks,
  validateConstruct,
} from "./mrna-construct";

/**
 * Assemble a strand and check it before anything is sampled.
 *
 * This is the one mRNA step that needs no Codonscope, no MCP and no bar: the
 * whole check is deterministic. It is also the check the professor's Fluc
 * campaign did not have, and its absence cost him his only real rerun.
 *
 * The coding region is pasted, not generated. Producing a starting CDS from a
 * protein is `codonscope translate --reverse`, which is not reachable yet.
 */

const STOPS = ["TAA", "TAG", "TGA"];

function strandSegments(report: ConstructReport) {
  const total = report.length || 1;
  return report.blocks.map((block) => ({
    ...block,
    percent: ((block.end - block.start) / total) * 100,
  }));
}

export function ConstructPanel() {
  const [protein, setProtein] = useState("");
  const [utr5, setUtr5] = useState("");
  const [coding, setCoding] = useState("");
  const [stop, setStop] = useState("TAA");
  const [utr3, setUtr3] = useState("");
  const [result, setResult] = useState<ConstructResult | null>(null);
  const [loading, setLoading] = useState(false);

  const clean = (value: string) => value.replace(/[\s\d>]/g, "").toUpperCase();

  async function submit() {
    setLoading(true);
    setResult(null);
    const blocks: ConstructBlock[] = [];
    if (utr5.trim()) blocks.push({ name: "utr5", sequence: clean(utr5), masked: true });
    blocks.push({ name: "coding_region", sequence: clean(coding), masked: false });
    blocks.push({ name: "stop", sequence: stop, masked: true });
    if (utr3.trim()) blocks.push({ name: "utr3", sequence: clean(utr3), masked: true });
    setResult(await validateConstruct(blocks, protein.trim() ? clean(protein) : null));
    setLoading(false);
  }

  const report = result && !isRejection(result) ? result : null;

  return (
    <section className="mrna-panel" aria-labelledby="mrna-construct-heading">
      <h2 id="mrna-construct-heading">Construct</h2>
      <p className="mrna-note">
        Deterministic, and it runs before anything is sampled. Nothing here is stored and nothing is
        executed. The coding region is pasted: deriving one from the protein is{" "}
        <code>codonscope translate --reverse</code>, which is not reachable yet.
      </p>

      <div className="mrna-fields">
        <label htmlFor="mrna-protein">
          The protein it must encode
          <textarea
            id="mrna-protein"
            rows={3}
            value={protein}
            onChange={(event) => setProtein(event.target.value)}
            placeholder="MEDAKNIKKGPAPFYPLEDG…"
          />
          <span className="mrna-count">{clean(protein).length} aa</span>
        </label>

        <label htmlFor="mrna-utr5">
          5&prime;UTR — fixed by the mask
          <textarea
            id="mrna-utr5"
            rows={2}
            value={utr5}
            onChange={(event) => setUtr5(event.target.value)}
            placeholder="AGAACATTTGCTTCTGACACAACTGTG…"
          />
          <span className="mrna-count">{clean(utr5).length} nt</span>
        </label>

        <label htmlFor="mrna-coding">
          Coding region — designed; this is what sampling changes
          <textarea
            id="mrna-coding"
            rows={4}
            value={coding}
            onChange={(event) => setCoding(event.target.value)}
            placeholder="ATGGAAGATGCAAAAAACATCAAGAAAGGG…"
          />
          <span className="mrna-count">{clean(coding).length} nt</span>
        </label>

        <label htmlFor="mrna-stop">
          Stop codon — fixed by the mask
          <select id="mrna-stop" value={stop} onChange={(event) => setStop(event.target.value)}>
            {STOPS.map((codon) => (
              <option key={codon} value={codon}>
                {codon}
              </option>
            ))}
          </select>
        </label>

        <label htmlFor="mrna-utr3">
          3&prime;UTR — fixed by the mask
          <textarea
            id="mrna-utr3"
            rows={2}
            value={utr3}
            onChange={(event) => setUtr3(event.target.value)}
            placeholder="GCTCGCTTTCTTGCTGTCCAATTTCTATTAAAGG…"
          />
          <span className="mrna-count">{clean(utr3).length} nt</span>
        </label>
      </div>

      <p>
        <button type="button" onClick={() => void submit()} disabled={loading || !clean(coding)}>
          {loading ? "Checking…" : "Validate construct"}
        </button>
      </p>

      {result && isRejection(result) ? (
        <p className="mrna-refused" role="status">
          These blocks cannot form a strand: {result.reason}
        </p>
      ) : null}

      {report ? (
        <div className="mrna-report" role="status">
          <p className={report.valid ? "mrna-verdict-ok" : "mrna-verdict-bad"}>
            {report.valid
              ? "This construct is valid. A campaign may run on it."
              : `This construct is refused: ${report.failed.length} check(s) failed.`}
          </p>

          <div className="mrna-strand" aria-hidden="true">
            {strandSegments(report).map((segment) => (
              <i
                key={segment.name}
                className={segment.masked ? "mrna-seg-fixed" : "mrna-seg-designed"}
                style={{ width: `${segment.percent}%` }}
              />
            ))}
          </div>
          <dl className="mrna-facts">
            <dt>length</dt>
            <dd>{report.length} nt</dd>
            <dt>mask</dt>
            <dd>
              <code>{report.mask || "none"}</code>
            </dd>
            <dt>designed</dt>
            <dd>
              {report.designed_spans.map((span) => `${span[0]}–${span[1]}`).join(", ") || "none"}
            </dd>
          </dl>
          <p className="mrna-note">
            The mask is derived from the blocks, never typed: a mask written beside them is a second
            source of truth that can disagree.
          </p>

          <ul className="mrna-checks">
            {orderedChecks(report).map((check) => (
              <li key={check.name} className={check.ok ? "mrna-ok" : "mrna-bad"}>
                <strong>{checkLabel(check.name)}</strong>
                <span>{check.detail}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
