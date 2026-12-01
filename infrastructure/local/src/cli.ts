import { probeHealth } from "./health.js";

try {
  console.log(JSON.stringify(await probeHealth(process.argv[2])));
} catch {
  console.error("Local synthetic health check failed");
  process.exitCode = 1;
}
