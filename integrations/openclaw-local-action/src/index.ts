import { defineToolPlugin } from "openclaw/plugin-sdk/tool-plugin";
import { Type } from "typebox";

import { runBrowserTask } from "./runtime.js";

const configSchema = Type.Object(
  {
    commandPath: Type.String({ description: "Absolute local-action-agent executable path." }),
    policyPath: Type.String({ description: "Absolute owner policy TOML path." }),
    workingDirectory: Type.Optional(Type.String()),
    screenAgentDomStatePath: Type.Optional(Type.String()),
    screenAgentDomRegistryPath: Type.Optional(Type.String()),
    allowExecution: Type.Optional(Type.Boolean({ default: false })),
    allowConsequential: Type.Optional(Type.Boolean({ default: false })),
    timeoutSeconds: Type.Optional(Type.Integer({ minimum: 5, maximum: 900, default: 300 })),
  },
  { additionalProperties: false },
);

const parameters = Type.Object(
  {
    task: Type.String({ minLength: 1, maxLength: 10_000 }),
    targetUrl: Type.Optional(Type.String({ maxLength: 2_048 })),
    targetTitle: Type.Optional(Type.String({ maxLength: 240 })),
    mode: Type.Union([Type.Literal("dry-run"), Type.Literal("execute")]),
    approveConsequential: Type.Optional(Type.Boolean({ default: false })),
  },
  { additionalProperties: false },
);

const outputSchema = Type.Object(
  {
    ok: Type.Boolean(),
    status: Type.String(),
    steps: Type.Optional(Type.Integer()),
    reason: Type.Optional(Type.String()),
    actions: Type.Array(Type.String()),
    exitCode: Type.Optional(Type.Integer()),
    error: Type.Optional(Type.String()),
  },
  { additionalProperties: false },
);

export default defineToolPlugin({
  id: "local-action-agent",
  name: "Local Action Agent",
  description: "Owner-policy-bounded local browser automation through Screen Agent.",
  configSchema,
  tools: (tool) => [
    tool({
      name: "local_browser_task",
      label: "Local Browser Task",
      description: (
        "Run one bounded browser task through Local Action Agent. Use dry-run unless live "
        + "execution is explicitly requested and enabled by the owner configuration."
      ),
      workspaceAccess: false,
      parameters,
      outputSchema,
      async execute(params, config, context) {
        return await runBrowserTask(params, config, { signal: context.signal });
      },
    }),
  ],
});
