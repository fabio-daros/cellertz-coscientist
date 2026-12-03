// The dev proxy is an allowlist: a route missing from it 404s in the browser
// while every unit test passes. That is how /api/mrna-construct shipped broken.
import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

// vitest runs with the app directory as its root.
const config = readFileSync("vite.config.ts", "utf8");

function proxyKeys(): string[] {
  const block = config.slice(config.indexOf("proxy: {"), config.indexOf("},\n    },"));
  return [...block.matchAll(/"(\/api\/[^"]+)": devApi/g)].map((m) => m[1]);
}

function declaredPaths(): { name: string; path: string }[] {
  const found: { name: string; path: string }[] = [];
  const files = readdirSync("src", { recursive: true, encoding: "utf8" })
    .filter((f) => f.endsWith(".ts") && !f.endsWith(".test.ts"));
  for (const file of files) {
    const source = readFileSync(`src/${file}`, "utf8");
    for (const m of source.matchAll(/export const ([A-Z_]+PATH) = "(\/api\/[^"]+)"/g)) {
      found.push({ name: m[1], path: m[2] });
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
