import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";

/**
 * The mRNA module has to be reachable from the App that is actually exported.
 *
 * This test exists because DesignJourney was built and tested in full while
 * being mounted only by LegacyWorkspace, which the exported App never renders,
 * so nobody could open it. A panel nobody can reach is not shipped.
 */

describe("the mRNA module is reachable from the exported App", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) } as Response),
    );
    window.history.replaceState({}, "", "/");
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    window.history.replaceState({}, "", "/");
  });

  it("is a nav button that is not disabled", () => {
    render(<App />);
    const button = screen.getByRole("button", { name: /mRNA Design/i });
    expect(button).not.toBeDisabled();
  });

  it("opens the construct panel when that button is clicked", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole("button", { name: /mRNA Design/i }));
    expect(await screen.findByRole("heading", { name: "Construct" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /validate construct/i })).toBeInTheDocument();
  });

  it("puts the module in the URL so a link reopens it", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole("button", { name: /mRNA Design/i }));
    expect(window.location.search).toContain("module=mrna");
  });

  it("opens on mRNA when the URL says so, without a click", async () => {
    window.history.replaceState({}, "", "/?module=mrna");
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Construct" })).toBeInTheDocument();
  });

  it("goes back to Protein Design, which stays the default", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole("button", { name: /mRNA Design/i }));
    await user.click(screen.getByRole("button", { name: /Protein Design/i }));
    expect(screen.queryByRole("heading", { name: "Construct" })).not.toBeInTheDocument();
    expect(window.location.search).not.toContain("module=mrna");
  });
});
