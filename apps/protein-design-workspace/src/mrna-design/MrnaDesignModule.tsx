import { useState } from "react";
import { ConstructPanel } from "./ConstructPanel";

/**
 * The mRNA workspace. Same two-tab shape as the protein module: setup on one
 * page, results on the other.
 *
 * Only what is built appears as a working panel. A step that is not built says
 * so and names what it waits on, rather than showing a shell that looks ready.
 */

type View = "campaign" | "results";

function initialView(): View {
  return new URLSearchParams(window.location.search).get("panel") === "results"
    ? "results"
    : "campaign";
}

function writeLocation(view: View) {
  const params = new URLSearchParams(window.location.search);
  params.set("module", "mrna");
  if (view === "results") {
    params.set("panel", "results");
  } else {
    params.delete("panel");
  }
  const query = params.toString();
  window.history.replaceState({}, "", query ? `/?${query}` : "/");
}

export function MrnaDesignModule() {
  const [view, setView] = useState<View>(initialView);
  function open(next: View) {
    setView(next);
    writeLocation(next);
  }
  return (
    <div className="mrna-module">
      <div className="protein-design-tabs" role="tablist" aria-label="mRNA Design">
        <button
          type="button"
          role="tab"
          aria-selected={view === "campaign"}
          onClick={() => open("campaign")}
        >
          Campaign
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={view === "results"}
          onClick={() => open("results")}
        >
          Results
        </button>
      </div>

      {view === "campaign" ? (
        <>
          <ConstructPanel />
          <section className="mrna-panel mrna-pending" aria-labelledby="mrna-campaign-pending">
            <h2 id="mrna-campaign-pending">Not built yet, on this tab</h2>
            <ul>
              <li>
                <strong>The request, and the fields a Supervisor extracts from it.</strong> Needs an
                mRNA Supervisor agent and its governed prompt in the admin.
              </li>
              <li>
                <strong>A UTR library.</strong> A UTR needs a name and a digest so a later campaign
                can vary it and still record which one it used. Pasting text gives a copy, not an
                identity.
              </li>
              <li>
                <strong>The bar, and gate 1.</strong> Blocked on the professor declaring which
                reference is the bar. With no profile no campaign can be approved, by design.
              </li>
            </ul>
          </section>
        </>
      ) : (
        <section className="mrna-panel mrna-pending" aria-labelledby="mrna-results-pending">
          <h2 id="mrna-results-pending">No campaign has run</h2>
          <p className="mrna-note">
            Sampling and evaluation run on Codonscope, behind an MCP server the maintainer is
            standing up. Until it answers, there is no library to pool, no front to draw and no
            verdict to report. This tab shows nothing rather than a shell that looks ready.
          </p>
          <ul>
            <li>
              <strong>The front.</strong> A scatter, never a sorted table: three axes, and the answer
              is a set. Needs the offline core (Pareto, dedupe) and one real round.
            </li>
            <li>
              <strong>Strategy contribution.</strong> What earns the next round&rsquo;s budget. It is
              a count, which is why it is not an agent&rsquo;s judgement.
            </li>
            <li>
              <strong>Rounds, and the one declared change.</strong> Reuses the rounds machinery the
              protein side already records.
            </li>
            <li>
              <strong>Gate 2.</strong> A second signature, over ten sequences rather than over a
              search. It appears only once a round returns a hit.
            </li>
          </ul>
        </section>
      )}
    </div>
  );
}
