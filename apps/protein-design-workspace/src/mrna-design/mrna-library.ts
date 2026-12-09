export const MRNA_LIBRARY_PATH = "/api/mrna-library";

/** The three axes, plus what the row came from. All three are maximised. */
export type LibraryRecord = {
  naturalness?: number;
  te_mean?: number;
  half_life_h?: number;
  nat?: number;
  te?: number;
  hl?: number;
  strategy?: string;
  id?: string;
  strand?: string;
};

export type DecileBin = {
  index: number;
  count: number;
  naturalness_low: number;
  naturalness_high: number;
  naturalness_median: number;
  pick_by_distance: boolean;
  design: { naturalness: number; te_mean: number; half_life_h: number; strategy: string; label: string };
};

export type LibraryAnalysis = {
  status: "library_analysed";
  records: number;
  duplicates_dropped: number;
  front: number;
  strands_available: boolean;
  composition: Record<string, { records: number; front: number }>;
  ranges: Record<string, [number, number]>;
  bins: DecileBin[];
};

export type LibraryRejection = { status: "library_rejected"; reason: string };
export type LibraryResult = LibraryAnalysis | LibraryRejection;

export function isRejection(result: LibraryResult): result is LibraryRejection {
  return result.status === "library_rejected";
}

/** The API knows these keys and refuses the rest, so send only these. */
const SENT = ["naturalness", "te_mean", "half_life_h", "nat", "te", "hl", "strategy", "id", "strand"] as const;

/**
 * His two published shapes: a JSON array (the library files) and one JSON
 * object per line (the `evaluate` output). Anything else is a parse error.
 */
export function parseLibrary(text: string): LibraryRecord[] | { error: string } {
  const trimmed = text.trim();
  if (trimmed === "") return { error: "the file is empty" };
  let rows: unknown[];
  if (trimmed.startsWith("[")) {
    try {
      const parsed: unknown = JSON.parse(trimmed);
      if (!Array.isArray(parsed)) return { error: "the file is not a list of records" };
      rows = parsed;
    } catch {
      return { error: "the file is not valid JSON" };
    }
  } else {
    rows = [];
    for (const [number, line] of trimmed.split("\n").entries()) {
      if (line.trim() === "") continue;
      try {
        rows.push(JSON.parse(line));
      } catch {
        return { error: `line ${number + 1} is not valid JSON` };
      }
    }
  }
  const records: LibraryRecord[] = [];
  for (const row of rows) {
    if (!row || typeof row !== "object") return { error: "a record is not an object" };
    const source = row as Record<string, unknown>;
    const kept: Record<string, unknown> = {};
    for (const key of SENT) {
      if (source[key] !== undefined) kept[key] = source[key];
    }
    records.push(kept as LibraryRecord);
  }
  return records;
}

export async function analyseLibrary(records: LibraryRecord[]): Promise<LibraryResult> {
  let response: Response;
  try {
    response = await fetch(MRNA_LIBRARY_PATH, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ records }),
    });
  } catch {
    return { status: "library_rejected", reason: "the server could not be reached" };
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return { status: "library_rejected", reason: "the reply was not JSON" };
  }
  if (!body || typeof body !== "object") {
    return { status: "library_rejected", reason: "the reply was not an object" };
  }
  const payload = body as Record<string, unknown>;
  if (payload.status === "library_analysed") return payload as unknown as LibraryAnalysis;
  return {
    status: "library_rejected",
    reason: typeof payload.reason === "string" ? payload.reason : "rejected",
  };
}
