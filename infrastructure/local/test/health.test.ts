import assert from "node:assert/strict";
import { once } from "node:events";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { test } from "node:test";

import { assertHealth, probeHealth } from "../src/health.js";

const healthy = { status: "ok", mode: "synthetic" };

test("accepts only the synthetic liveness schema", () => {
  assert.doesNotThrow(() => assertHealth(healthy));
  for (const value of [null, [], "ok", {}, { status: "ok" },
    { status: "ok", mode: "production" }, { ...healthy, token: "synthetic" }]) {
    assert.throws(() => assertHealth(value), /Unexpected synthetic/);
  }
});

test("refuses remote URLs, credentials and non-HTTP protocols", async () => {
  for (const url of ["https://127.0.0.1", "http://example.invalid",
    "file:///tmp/healthz", "http://synthetic:synthetic@localhost"]) {
    await assert.rejects(probeHealth(url), /Only local HTTP/);
  }
});

test("probes a loopback HTTP fixture and rejects its failure modes", async (t) => {
  // Explicitly synthetic HTTP fixture; never a provider or Telegram endpoint.
  let mode = "healthy";
  const server = createServer((request, response) => {
    assert.equal(request.method, "GET");
    assert.equal(request.url, "/healthz");
    if (mode === "timeout") return;
    if (mode === "redirect") {
      response.writeHead(302, { Location: "https://example.invalid" });
      response.end();
      return;
    }
    response.writeHead(mode === "failure" ? 503 : 200, { "Content-Type": "application/json" });
    response.end(mode === "invalid-json" ? "invalid" : JSON.stringify(
      mode === "wrong-mode" ? { ...healthy, mode: "production" } : healthy,
    ));
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  t.after(() => {
    server.closeAllConnections();
    server.close();
  });
  const url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const results = await Promise.all(Array.from({ length: 10 }, () => probeHealth(url)));
  assert.ok(results.every(result => result.mode === "synthetic"));
  for (const failure of ["failure", "invalid-json", "wrong-mode", "redirect", "timeout"]) {
    mode = failure;
    await assert.rejects(probeHealth(url, failure === "timeout" ? 50 : 2000));
  }
  server.closeAllConnections();
  await new Promise<void>((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
  await assert.rejects(probeHealth(url));
});
