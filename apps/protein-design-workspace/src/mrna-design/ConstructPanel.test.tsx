import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ConstructPanel } from "./ConstructPanel";
import { MrnaDesignModule } from "./MrnaDesignModule";

/** The panel renders what the server reports and never decides validity itself. */

const PROTEIN = "MAAA";
const CODING = "ATGGCTGCTGCT";

function report(overrides: Record<string, unknown> = {}) {
  return {
    status: "construct_validated",
    valid: true,
    failed: [],
    length: 21,
    mask: "0-3,15-21",
    designed_spans: [[3, 15]],
    blocks: [
      { name: "utr5", start: 0, end: 3, masked: true },
      { name: "coding_region", start: 3, end: 15, masked: false },
      { name: "stop", start: 15, end: 18, masked: true },
      { name: "utr3", start: 18, end: 21, masked: true },
    ],
    checks: [
      { name: "one_designed_region", ok: true, detail: "1 designed region(s)" },
      { name: "in_frame", ok: true, detail: "12 nt designed" },
      { name: "no_internal_stop", ok: true, detail: "0 stop codon(s)" },
      { name: "starts_with_methionine", ok: true, detail: "first residue is M" },
      { name: "stop_codon_follows", ok: true, detail: "the codon after is TAA" },
      { name: "translates_back", ok: true, detail: "4 aa, identical" },
    ],
    ...overrides,
  };
}

function reply(body: unknown, ok = true) {
  return { ok, json: async () => body } as Response;
}

describe("ConstructPanel", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  async function fill() {
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/the protein it must encode/i), PROTEIN);
    await user.type(screen.getByLabelText(/coding region/i), CODING);
    return user;
  }

  it("will not submit without a coding region", () => {
    render(<ConstructPanel />);
    expect(screen.getByRole("button", { name: /validate construct/i })).toBeDisabled();
  });

  it("sends the blocks in order, with only the coding region unmasked", async () => {
    (fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue(reply(report()));
    render(<ConstructPanel />);
    const user = await fill();
    await user.click(screen.getByRole("button", { name: /validate construct/i }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [path, init] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(path).toBe("/api/mrna-construct");
    const body = JSON.parse(String((init as RequestInit).body));
    expect(body.protein).toBe(PROTEIN);
    expect(body.blocks.map((block: { name: string }) => block.name)).toEqual([
      "coding_region",
      "stop",
    ]);
    expect(body.blocks.map((block: { masked: boolean }) => block.masked)).toEqual([false, true]);
  });

  it("strips whitespace, digits and FASTA markers before sending", async () => {
    (fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue(reply(report()));
    render(<ConstructPanel />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/coding region/i), "atg gct 1 gct{enter}gct");
    await user.click(screen.getByRole("button", { name: /validate construct/i }));

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [, init] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    const body = JSON.parse(String((init as RequestInit).body));
    expect(body.blocks[0].sequence).toBe("ATGGCTGCTGCT");
  });

  it("shows the derived mask and the checks the server returned", async () => {
    (fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue(reply(report()));
    render(<ConstructPanel />);
    const user = await fill();
    await user.click(screen.getByRole("button", { name: /validate construct/i }));

    expect(await screen.findByText(/this construct is valid/i)).toBeInTheDocument();
    expect(screen.getByText("0-3,15-21")).toBeInTheDocument();
    expect(screen.getByText("21 nt")).toBeInTheDocument();
    expect(
      screen.getByText(/translates back to the declared protein/i),
    ).toBeInTheDocument();
  });

  it("reports a refusal as a refusal, with the failed check named", async () => {
    (fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue(
      reply(
        report({
          status: "construct_invalid",
          valid: false,
          failed: ["stop_codon_follows"],
          checks: [
            { name: "stop_codon_follows", ok: false, detail: "the codon after is missing" },
          ],
        }),
      ),
    );
    render(<ConstructPanel />);
    const user = await fill();
    await user.click(screen.getByRole("button", { name: /validate construct/i }));

    expect(await screen.findByText(/this construct is refused/i)).toBeInTheDocument();
    expect(screen.getByText(/the codon after is missing/i)).toBeInTheDocument();
  });

  it("says so when the blocks cannot form a strand at all", async () => {
    (fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue(
      reply({ status: "construct_rejected", reason: "block_not_dna:coding_region:N", valid: false }, false),
    );
    render(<ConstructPanel />);
    const user = await fill();
    await user.click(screen.getByRole("button", { name: /validate construct/i }));

    expect(await screen.findByText(/cannot form a strand/i)).toBeInTheDocument();
    expect(screen.getByText(/block_not_dna/)).toBeInTheDocument();
  });

  it("does not claim a construct is valid when the server is unreachable", async () => {
    (fetch as unknown as ReturnType<typeof vi.fn>).mockRejectedValue(new Error("offline"));
    render(<ConstructPanel />);
    const user = await fill();
    await user.click(screen.getByRole("button", { name: /validate construct/i }));

    expect(await screen.findByText(/could not be reached/i)).toBeInTheDocument();
    expect(screen.queryByText(/this construct is valid/i)).not.toBeInTheDocument();
  });
});

describe("MrnaDesignModule", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("opens on the campaign tab with the construct panel reachable", () => {
    render(<MrnaDesignModule />);
    expect(screen.getByRole("tab", { name: "Campaign" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("button", { name: /validate construct/i })).toBeInTheDocument();
  });

  it("offers the library panel on Results, and still names what is not built", async () => {
    const user = userEvent.setup();
    render(<MrnaDesignModule />);
    await user.click(screen.getByRole("tab", { name: "Results" }));
    expect(screen.getByLabelText(/^evaluated library$/i)).toBeInTheDocument();
    expect(screen.getByText(/behind an MCP server/i)).toBeInTheDocument();
    expect(screen.getByText(/the front as a scatter/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /approve/i })).not.toBeInTheDocument();
  });
});
