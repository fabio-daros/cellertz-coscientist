import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { parseLibrary } from "./mrna-library";

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState({}, "", "/");
});

describe("parseLibrary", () => {
  it("reads a published JSON list", () => {
    const rows = parseLibrary('[{"nat": 0.8, "te": 4, "hl": 5, "strategy": "t05"}]');
    expect(rows).toEqual([{ nat: 0.8, te: 4, hl: 5, strategy: "t05" }]);
  });

  it("reads the one-object-per-line shape codonscope evaluate writes", () => {
    const rows = parseLibrary(
      '{"naturalness": 0.8, "te_mean": 4, "half_life_h": 5, "strand": "ACGT"}\n' +
        '{"naturalness": 0.7, "te_mean": 3, "half_life_h": 6, "strand": "TGCA"}\n',
    );
    expect(Array.isArray(rows) && rows.length).toBe(2);
  });

  it("drops keys the API refuses, so his own files go through", () => {
    // His published library carries `pareto`, which the edge does not accept.
    const rows = parseLibrary('[{"nat": 0.8, "te": 4, "hl": 5, "pareto": true}]');
    expect(rows).toEqual([{ nat: 0.8, te: 4, hl: 5 }]);
  });

  it("names the line that is not JSON", () => {
    expect(parseLibrary('{"nat": 1}\nnope\n')).toEqual({ error: "line 2 is not valid JSON" });
  });

  it("refuses an empty file", () => {
    expect(parseLibrary("   ")).toEqual({ error: "the file is empty" });
  });
});

function upload(text: string, name = "library.jsonl") {
  return new File([text], name, { type: "application/json" });
}

async function openResults() {
  const user = userEvent.setup();
  window.history.replaceState({}, "", "/?module=mrna&panel=results");
  render(<App />);
  return user;
}

describe("the library panel, reached the way a person reaches it", () => {
  it("is on the Results tab of the mRNA module in the real App", async () => {
    await openResults();
    expect(await screen.findByLabelText(/^evaluated library$/i)).toBeInTheDocument();
  });

  it("draws what the server reports and never decides the front itself", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      json: async () => ({
        status: "library_analysed",
        records: 3,
        duplicates_dropped: 1,
        front: 2,
        strands_available: true,
        composition: { t05: { records: 2, front: 1 }, beam150: { records: 1, front: 1 } },
        ranges: { naturalness: [0.4, 0.8] },
        bins: [
          {
            index: 1,
            count: 2,
            naturalness_low: 0.4,
            naturalness_high: 0.8,
            naturalness_median: 0.6,
            pick_by_distance: true,
            design: { naturalness: 0.8, te_mean: 4, half_life_h: 5, strategy: "t05", label: "t05_1" },
          },
        ],
      }),
    } as Response);
    const user = await openResults();
    await user.upload(await screen.findByLabelText(/^evaluated library$/i), upload('{"nat":0.8,"te":4,"hl":5}'));
    expect(await screen.findByText("t05_1")).toBeInTheDocument();
    // the naturalness range of the front, and of the single bin that spans it
    expect(screen.getAllByText("0.4000 – 0.8000")).toHaveLength(2);
    expect(screen.getByRole("row", { name: /beam150 1 1/ })).toBeInTheDocument();
  });

  it("says a library with no strands could not be deduplicated", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      json: async () => ({
        status: "library_analysed",
        records: 2,
        duplicates_dropped: 0,
        front: 1,
        strands_available: false,
        composition: { t05: { records: 2, front: 1 } },
        ranges: {},
        bins: [],
      }),
    } as Response);
    const user = await openResults();
    await user.upload(await screen.findByLabelText(/^evaluated library$/i), upload('{"nat":0.8,"te":4,"hl":5}'));
    expect(await screen.findByText(/not possible — no strands/i)).toBeInTheDocument();
    expect(screen.getByText(/cannot be reproduced from metrics alone/i)).toBeInTheDocument();
  });

  it("does not invent an analysis when the server is unreachable", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("down"));
    const user = await openResults();
    await user.upload(await screen.findByLabelText(/^evaluated library$/i), upload('{"nat":0.8,"te":4,"hl":5}'));
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not be reached/i);
    expect(screen.queryByText(/on the front/i)).not.toBeInTheDocument();
  });

  it("reports a parse error without calling the server", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    const user = await openResults();
    await user.upload(await screen.findByLabelText(/^evaluated library$/i), upload("nao sou json"));
    expect(await screen.findByRole("alert")).toHaveTextContent(/line 1 is not valid JSON/i);
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
