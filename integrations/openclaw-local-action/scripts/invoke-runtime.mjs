#!/usr/bin/env node

import { runBrowserTask } from "../dist/runtime.js";

let input = "";
process.stdin.setEncoding("utf8");
for await (const chunk of process.stdin) input += chunk;

try {
  const request = JSON.parse(input);
  if (!request || typeof request !== "object" || !request.params || !request.config) {
    throw new Error("Expected params and config objects");
  }
  const result = await runBrowserTask(request.params, request.config);
  process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
  process.exitCode = result.ok ? 0 : 1;
} catch (error) {
  process.stdout.write(`${JSON.stringify({
    ok: false,
    status: "error",
    actions: [],
    error: error instanceof Error ? error.message : "Unknown runtime invocation error",
  }, null, 2)}\n`);
  process.exitCode = 1;
}
