/** The construct validator's edge. It computes and returns; it runs nothing. */

export const MRNA_CONSTRUCT_PATH = "/api/mrna-construct";

export type ConstructBlock = {
  name: string;
  sequence: string;
  masked: boolean;
};

export type ConstructCheck = {
  name: string;
  ok: boolean;
  detail: string;
};

export type ConstructSpan = {
  name: string;
  start: number;
  end: number;
  masked: boolean;
};

export type ConstructReport = {
  status: string;
  valid: boolean;
  failed: string[];
  length: number;
  mask: string;
  designed_spans: number[][];
  blocks: ConstructSpan[];
  checks: ConstructCheck[];
};

export type ConstructRejection = {
  status: "construct_rejected";
  reason: string;
  valid: false;
};

export type ConstructResult = ConstructReport | ConstructRejection;

export function isRejection(result: ConstructResult): result is ConstructRejection {
  return result.status === "construct_rejected";
}

/** The check names, in the order the panel lists them. A name the server adds later still renders. */
const ORDER = [
  "one_designed_region",
  "in_frame",
  "starts_with_methionine",
  "no_internal_stop",
  "stop_codon_follows",
  "translates_back",
];

export function orderedChecks(report: ConstructReport): ConstructCheck[] {
  const known = ORDER.map((name) => report.checks.find((check) => check.name === name)).filter(
    (check): check is ConstructCheck => check !== undefined,
  );
  const rest = report.checks.filter((check) => !ORDER.includes(check.name));
  return [...known, ...rest];
}

/** Human wording for a check name. An unknown name falls back to the name itself. */
export function checkLabel(name: string): string {
  const labels: Record<string, string> = {
    one_designed_region: "One designed region",
    in_frame: "The designed region is in frame",
    starts_with_methionine: "Starts with methionine",
    no_internal_stop: "No stop codon inside the designed region",
    stop_codon_follows: "A stop codon follows the designed region",
    translates_back: "Translates back to the declared protein",
  };
  return labels[name] ?? name;
}

export async function validateConstruct(
  blocks: ConstructBlock[],
  protein: string | null,
): Promise<ConstructResult> {
  let response: Response;
  try {
    response = await fetch(MRNA_CONSTRUCT_PATH, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ blocks, protein }),
    });
  } catch {
    return { status: "construct_rejected", reason: "the server could not be reached", valid: false };
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return { status: "construct_rejected", reason: "the reply was not JSON", valid: false };
  }
  if (!body || typeof body !== "object") {
    return { status: "construct_rejected", reason: "the reply was not an object", valid: false };
  }
  const payload = body as Record<string, unknown>;
  if (typeof payload.status !== "string") {
    return { status: "construct_rejected", reason: "the reply had no status", valid: false };
  }
  if (payload.status === "construct_rejected") {
    return {
      status: "construct_rejected",
      reason: typeof payload.reason === "string" ? payload.reason : "rejected",
      valid: false,
    };
  }
  return payload as unknown as ConstructReport;
}
