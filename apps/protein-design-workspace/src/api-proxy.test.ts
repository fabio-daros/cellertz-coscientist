// The dev proxy is an allowlist: a route missing from it 404s in the browser
// while every unit test passes. That is how /api/mrna-construct shipped broken.
// Files are read with import.meta.glob so this needs no node types.
import { describe, expect, it } from "vitest";

// Vite requires these option objects to be inline literals.
const config = Object.values(
  import.meta.glob("../vite.config.ts", {
    query: "?raw",
    import: "default",
    eager: true,
  }) as Record<string, string>,
)[0];

const sources = import.meta.glob("./**/*.ts", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

function proxyKeys(): string[] {
  const block = config.slice(config.indexOf("proxy: {"), config.indexOf("},\n    },"));
  return [...block.matchAll(/"(\/api\/[^"]+)": devApi/g)].map((match) => match[1]);
}

function declaredPaths(): { name: string; path: string }[] {
  const found: { name: string; path: string }[] = [];
  for (const [file, source] of Object.entries(sources)) {
    if (file.endsWith(".test.ts")) continue;
    for (const match of source.matchAll(/export const ([A-Z_]+PATH) = "(\/api\/[^"]+)"/g)) {
      found.push({ name: match[1], path: match[2] });
    }
  }
  return found;
}

describe("the dev proxy reaches every API path the app calls", () => {
  it("found the paths and the proxy keys", () => {
    expect(proxyKeys().length).toBeGreaterThan(10);
    expect(declaredPaths().length).toBeGreaterThan(10);
  });

  it("forwards each declared path, by prefix", () => {
    const keys = proxyKeys();
    const unreachable = declaredPaths()
      .filter(({ path }) => !keys.some((key) => path === key || path.startsWith(`${key}/`)))
      .map(({ name, path }) => `${name} (${path})`);
    expect(unreachable).toEqual([]);
  });

  it("includes the mRNA construct route", () => {
    expect(proxyKeys()).toContain("/api/mrna-construct");
  });
});
