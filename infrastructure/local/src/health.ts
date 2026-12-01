/** Local development smoke check. This is not a shared product API contract. */
export interface HealthReport {
  status: "ok";
  mode: "synthetic";
}

export function assertHealth(value: unknown): asserts value is HealthReport {
  if (
    typeof value !== "object" || value === null ||
    !("status" in value) || value.status !== "ok" ||
    !("mode" in value) || value.mode !== "synthetic" ||
    Object.keys(value).length !== 2
  ) {
    throw new Error("Unexpected synthetic health response");
  }
}

export async function probeHealth(
  baseUrl = "http://127.0.0.1:9000",
  timeoutMs = 2000,
): Promise<HealthReport> {
  const url = new URL(baseUrl);
  if (
    url.protocol !== "http:" || url.username || url.password ||
    !["127.0.0.1", "[::1]", "localhost"].includes(url.hostname)
  ) {
    throw new Error("Only local HTTP synthetic checks are allowed");
  }
  url.pathname = "/healthz";
  url.search = "";
  url.hash = "";
  const response = await fetch(url, {
    signal: AbortSignal.timeout(timeoutMs),
    redirect: "error",
  });
  if (response.status !== 200) {
    throw new Error(`Health check returned HTTP ${response.status}`);
  }
  const body: unknown = await response.json();
  assertHealth(body);
  return body;
}
