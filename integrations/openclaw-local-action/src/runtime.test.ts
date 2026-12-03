import { chmod, mkdtemp, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { describe, expect, test } from "vitest";

import { buildCommand, runBrowserTask, validateRequest } from "./runtime.js";

const baseConfig = {
  commandPath: "/absolute/local-action-agent",
  policyPath: "/absolute/policy.toml",
};

describe("request validation", () => {
  test("requires exactly one target identity", () => {
    expect(() => validateRequest({ task: "test", mode: "dry-run" }, baseConfig)).toThrow(
      "exactly one",
    );
    expect(() => validateRequest({
      task: "test",
      targetUrl: "https://example.com",
      targetTitle: "Example",
      mode: "dry-run",
    }, baseConfig)).toThrow("exactly one");
  });

  test("rejects unsafe URL forms and relative config paths", () => {
    expect(() => validateRequest({
      task: "test",
      targetUrl: "javascript:alert(1)",
      mode: "dry-run",
    }, baseConfig)).toThrow("HTTP(S)");
    expect(() => validateRequest({
      task: "test",
      targetTitle: "Fixture",
      mode: "dry-run",
    }, { ...baseConfig, policyPath: "policy.toml" })).toThrow("absolute");
  });

  test("owner config gates live and consequential execution", () => {
    expect(() => validateRequest({
      task: "test",
      targetTitle: "Fixture",
      mode: "execute",
    }, baseConfig)).toThrow("disabled");
    expect(() => validateRequest({
      task: "test",
      targetTitle: "Fixture",
      mode: "dry-run",
      approveConsequential: true,
    }, { ...baseConfig, allowConsequential: true })).toThrow("execute mode");
    expect(() => validateRequest({
      task: "test",
      targetTitle: "Fixture",
      mode: "execute",
      approveConsequential: true,
    }, { ...baseConfig, allowExecution: true })).toThrow("consequential");
  });

  test("requires owner paths and recognizes only declared modes", () => {
    expect(() => validateRequest({
      task: "test",
      targetTitle: "Fixture",
      mode: "dry-run",
    }, { ...baseConfig, commandPath: "" })).toThrow("commandPath is required");
    expect(() => validateRequest({
      task: "test",
      targetTitle: "Fixture",
      mode: "unexpected" as "dry-run",
    }, baseConfig)).toThrow("mode must be");
  });
});

test("task stays on stdin and out of process arguments", () => {
  const params = validateRequest({
    task: "private task value",
    targetTitle: "Fixture",
    mode: "execute",
  }, { ...baseConfig, allowExecution: true });
  const command = buildCommand(params, { ...baseConfig, allowExecution: true });

  expect(command.args).not.toContain("private task value");
  expect(command.args).toContain("--task-stdin");
  expect(command.args).toContain("--execute");
});

test("runs a shell-free executable and parses bounded JSON", async () => {
  const directory = await mkdtemp(join(tmpdir(), "openclaw-local-action-"));
  const marker = join(directory, "should-not-exist");
  const command = join(directory, "fake-agent.mjs");
  const policy = join(directory, "policy.toml");
  await writeFile(policy, "version = 1\n");
  await writeFile(command, `#!/usr/bin/env node
let task = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", chunk => task += chunk);
process.stdin.on("end", () => process.stdout.write(JSON.stringify({
  status: "dry-run", steps: 0, reason: task, actions: []
})));
`);
  await chmod(command, 0o755);

  const hostile = `inspect fixture; touch ${marker}`;
  const result = await runBrowserTask({
    task: hostile,
    targetUrl: "https://example.com",
    mode: "dry-run",
  }, { commandPath: command, policyPath: policy });

  expect(result.ok).toBe(true);
  expect(result.reason).toBe(hostile);
  await expect(readFile(marker)).rejects.toThrow();
});

test("preserves bounded non-success loop statuses", async () => {
  const directory = await mkdtemp(join(tmpdir(), "openclaw-local-action-status-"));
  const command = join(directory, "fake-agent.mjs");
  const policy = join(directory, "policy.toml");
  await writeFile(policy, "version = 1\n");
  await writeFile(command, `#!/usr/bin/env node
process.stdin.resume();
process.stdin.on("end", () => process.stdout.write(JSON.stringify({
  status: "stagnated", steps: 2, reason: "repeated action limit reached", actions: ["click"]
})));
`);
  await chmod(command, 0o755);

  const result = await runBrowserTask({
    task: "click once",
    targetTitle: "Fixture",
    mode: "dry-run",
  }, { commandPath: command, policyPath: policy });

  expect(result).toMatchObject({
    ok: false,
    status: "stagnated",
    steps: 2,
    actions: ["click"],
  });
});
