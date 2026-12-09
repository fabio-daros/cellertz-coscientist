import { useState } from "react";
import { ConstructPanel } from "./ConstructPanel";
import { LibraryPanel } from "./LibraryPanel";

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
        <>
          <LibraryPanel />
          <section className="mrna-panel mrna-pending" aria-labelledby="mrna-results-pending">
            <h2 id="mrna-results-pending">Not built yet, on this tab</h2>
            <p className="mrna-note">
              The panel above pools and prioritizes a library that was evaluated somewhere else.
              Running the campaign that produces one needs Codonscope, behind an MCP server the
              maintainer is standing up. Until it answers, no round starts here.
            </p>
            <ul>
              <li>
                <strong>The front as a scatter.</strong> Three axes and the answer is a set, so a
                picture, never a sorted table. The counts above are the honest part of it.
              </li>
              <li>
                <strong>The distance step inside a bin.</strong> His pick maximises nucleotide
                distance to the designs already chosen. It needs strands, which a published
                metrics library does not carry.
              </li>
              <li>
                <strong>Rounds, and the one declared change.</strong> Reuses the rounds machinery
                the protein side already records.
              </li>
              <li>
                <strong>Gate 2.</strong> A second signature, over ten sequences rather than over a
                search. It appears only once a round returns a hit.
              </li>
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
