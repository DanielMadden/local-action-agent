import { constants as fsConstants } from "node:fs";
import { access } from "node:fs/promises";
import { isAbsolute } from "node:path";
import { spawn } from "node:child_process";

export const MAX_TASK_LENGTH = 10_000;
const MAX_STDOUT_BYTES = 1024 * 1024;
const KNOWN_STATUSES = new Set([
  "complete",
  "dry-run",
  "blocked",
  "denied",
  "confirmation-required",
  "stagnated",
  "step-limit",
  "error",
]);

export type BrowserTaskParams = {
  task: string;
  targetUrl?: string;
  targetTitle?: string;
  mode: "dry-run" | "execute";
  approveConsequential?: boolean;
};

export type LocalActionConfig = {
  commandPath: string;
  policyPath: string;
  workingDirectory?: string;
  screenAgentDomStatePath?: string;
  screenAgentDomRegistryPath?: string;
  allowExecution?: boolean;
  allowConsequential?: boolean;
  timeoutSeconds?: number;
};

export type BrowserTaskResult = {
  ok: boolean;
  status: string;
  steps?: number;
  reason?: string;
  actions: string[];
  exitCode?: number;
  error?: string;
};

type RunOptions = {
  signal?: AbortSignal;
};

function requireAbsolutePath(value: string | undefined, name: string): string | undefined {
  if (value === undefined) return undefined;
  if (!isAbsolute(value)) throw new Error(`${name} must be an absolute path`);
  return value;
}

export function validateRequest(
  params: BrowserTaskParams,
  config: LocalActionConfig,
): BrowserTaskParams {
  const task = params.task.trim();
  if (!task) throw new Error("task must not be empty");
  if (task.length > MAX_TASK_LENGTH) {
    throw new Error(`task exceeds ${MAX_TASK_LENGTH} characters`);
  }
  const targetUrl = params.targetUrl?.trim() || undefined;
  const targetTitle = params.targetTitle?.trim() || undefined;
  if (Boolean(targetUrl) === Boolean(targetTitle)) {
    throw new Error("provide exactly one of targetUrl or targetTitle");
  }
  if (targetUrl) {
    const parsed = new URL(targetUrl);
    if (!["http:", "https:"].includes(parsed.protocol) || parsed.username || parsed.password) {
      throw new Error("targetUrl must be an absolute HTTP(S) URL without credentials");
    }
  }
  if (targetTitle && targetTitle.length > 240) {
    throw new Error("targetTitle exceeds 240 characters");
  }
  if (!(["dry-run", "execute"] as const).includes(params.mode)) {
    throw new Error("mode must be dry-run or execute");
  }
  if (!config.commandPath) throw new Error("commandPath is required");
  if (!config.policyPath) throw new Error("policyPath is required");
  requireAbsolutePath(config.commandPath, "commandPath");
  requireAbsolutePath(config.policyPath, "policyPath");
  requireAbsolutePath(config.workingDirectory, "workingDirectory");
  requireAbsolutePath(config.screenAgentDomStatePath, "screenAgentDomStatePath");
  requireAbsolutePath(config.screenAgentDomRegistryPath, "screenAgentDomRegistryPath");
  if (params.mode === "execute" && !config.allowExecution) {
    throw new Error("live execution is disabled by the owner plugin configuration");
  }
  if (params.approveConsequential && params.mode !== "execute") {
    throw new Error("consequential approval requires execute mode");
  }
  if (params.approveConsequential && !config.allowConsequential) {
    throw new Error("consequential approval is disabled by the owner plugin configuration");
  }
  return { ...params, task, targetUrl, targetTitle };
}

export function buildCommand(
  params: BrowserTaskParams,
  config: LocalActionConfig,
): { command: string; args: string[] } {
  const args = ["--policy", config.policyPath, "run", "--task-stdin"];
  if (params.targetUrl) args.push("--target-url", params.targetUrl);
  if (params.targetTitle) args.push("--target-title", params.targetTitle);
  if (params.mode === "execute") args.push("--execute");
  if (params.approveConsequential) args.push("--approve-consequential");
  return { command: config.commandPath, args };
}

function childEnvironment(config: LocalActionConfig): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = {};
  for (const name of ["HOME", "PATH", "TMPDIR", "LANG", "LC_ALL", "NO_COLOR"]) {
    if (process.env[name] !== undefined) env[name] = process.env[name];
  }
  if (config.screenAgentDomStatePath) {
    env.SCREEN_AGENT_DOM_STATE_PATH = config.screenAgentDomStatePath;
  }
  if (config.screenAgentDomRegistryPath) {
    env.SCREEN_AGENT_DOM_REGISTRY_PATH = config.screenAgentDomRegistryPath;
  }
  return env;
}

function normalizeResult(value: unknown, exitCode: number): BrowserTaskResult {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Local Action Agent returned a non-object JSON result");
  }
  const raw = value as Record<string, unknown>;
  const status = typeof raw.status === "string" ? raw.status : "error";
  if (!KNOWN_STATUSES.has(status)) {
    throw new Error("Local Action Agent returned an unknown status");
  }
  const actions = Array.isArray(raw.actions)
    ? raw.actions.filter((item): item is string => typeof item === "string").slice(0, 100)
    : [];
  return {
    ok: exitCode === 0 && ["complete", "dry-run"].includes(status),
    status,
    ...(typeof raw.steps === "number" ? { steps: raw.steps } : {}),
    ...(typeof raw.reason === "string" ? { reason: raw.reason.slice(0, 1000) } : {}),
    actions,
    exitCode,
    ...(typeof raw.error === "string" ? { error: raw.error.slice(0, 1000) } : {}),
  };
}

export async function runBrowserTask(
  rawParams: BrowserTaskParams,
  config: LocalActionConfig,
  options: RunOptions = {},
): Promise<BrowserTaskResult> {
  const params = validateRequest(rawParams, config);
  await access(config.commandPath, fsConstants.X_OK);
  await access(config.policyPath, fsConstants.R_OK);
  const { command, args } = buildCommand(params, config);
  const timeoutSeconds = Math.min(900, Math.max(5, config.timeoutSeconds ?? 300));

  return await new Promise<BrowserTaskResult>((resolve) => {
    const child = spawn(command, args, {
      cwd: config.workingDirectory,
      env: childEnvironment(config),
      shell: false,
      stdio: ["pipe", "pipe", "pipe"],
    });
    let stdout = "";
    let finished = false;
    let forceKillTimer: NodeJS.Timeout | undefined;

    const finish = (result: BrowserTaskResult) => {
      if (finished) return;
      finished = true;
      clearTimeout(timeout);
      options.signal?.removeEventListener("abort", abort);
      resolve(result);
    };
    const stop = (error: string) => {
      child.kill("SIGTERM");
      forceKillTimer = setTimeout(() => {
        if (child.exitCode === null) child.kill("SIGKILL");
      }, 1000);
      forceKillTimer.unref();
      finish({ ok: false, status: "error", actions: [], error });
    };
    const abort = () => stop("OpenClaw cancelled the browser task");
    const timeout = setTimeout(() => stop("Local Action Agent timed out"), timeoutSeconds * 1000);
    options.signal?.addEventListener("abort", abort, { once: true });
    if (options.signal?.aborted) abort();

    child.stdout.setEncoding("utf8");
    child.stdout.on("data", (chunk: string) => {
      if (Buffer.byteLength(stdout) + Buffer.byteLength(chunk) > MAX_STDOUT_BYTES) {
        stop("Agent output exceeded 1 MiB");
        return;
      }
      stdout += chunk;
    });
    child.stderr.resume();
    child.stdin.on("error", () => {});
    child.on("error", () => finish({
      ok: false,
      status: "error",
      actions: [],
      error: "Local Action Agent could not be started",
    }));
    child.on("close", (code) => {
      let decoded: unknown;
      try {
        decoded = JSON.parse(stdout);
      } catch {
        finish({
          ok: false,
          status: "error",
          actions: [],
          exitCode: code ?? 1,
          error: "Local Action Agent returned invalid JSON",
        });
        return;
      }
      try {
        finish(normalizeResult(decoded, code ?? 1));
      } catch {
        finish({
          ok: false,
          status: "error",
          actions: [],
          exitCode: code ?? 1,
          error: "Local Action Agent returned an unsupported result",
        });
      }
    });
    child.stdin.end(params.task);
  });
}
