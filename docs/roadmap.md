# Product roadmap

Local Action Agent is intended to become a local-first operator and practical
Codex alternative. Its five replaceable layers are:

```text
owner intent
  -> planner and model router
  -> typed proposal
  -> owner policy and approval engine
  -> Screen Agent, OpenClaw, or code executor
  -> observation, verification, and recovery
```

Models choose how to advance a task. They never grant themselves tools,
domains, credentials, filesystem scope, spending, messaging, or execution
authority.

## v0.2: dependable browser operator

- Typed navigate, click, type, select, scroll, press, wait, and submit actions
- Bind actions to a canonical tab, URL, observation ID, and freshness window
- Resolve targets before final policy evaluation
- Consequence classification for submit, download, destructive, purchase, and
  cross-origin actions
- Per-domain and per-workflow action policies
- Verification after every action and canonical URL checks after navigation
- Pause, resume, cancel, takeover, and a fast kill switch
- Sanitized structured run journal
- Fixture flows and benchmarks across installed local models
- Visual escalation to `qwen2.5vl` only when DOM/accessibility evidence fails
- `doctor`, `inspect`, `plan`, `run`, `resume`, `benchmark`, and
  `explain-policy` commands

## v0.3: reusable automation

- Teach mode and parameterized workflow recording
- Deterministic replay with selector drift recovery
- Workflow versions, diffs, rollback, assertions, and idempotency keys
- SQLite checkpoints and crash-safe resume
- Named inputs, outputs, and executor-only secret references
- Keychain-backed credential filling that never exposes secrets to a model
- Human handoff for CAPTCHA, passkeys, SSO, and one-time codes
- Upload roots, download directories, MIME validation, and file limits
- Ollama, LM Studio, MLX, and OpenAI-compatible model adapters
- Separate planner, visual interpreter, verifier, and recovery models
- Screen Agent, OpenClaw, fake, and Playwright executor adapters

## v0.4: local coding and computer agent

- Workspace-scoped read, search, create, patch, move, and delete tools
- Audited command templates followed by carefully governed shell execution
- Git status, diffs, branches, commits, worktrees, tests, builds, and rollback
- Automatic local guidance discovery (`AGENTS.md`, README, and docs)
- macOS Accessibility actions beyond Chrome
- Project, workflow, and user memory with provenance and forget controls
- Bounded subagents for exploration, documentation, implementation, and review
- Planner/executor/verifier separation for code and computer work

## v0.5: personal automation platform

- Local dashboard with live state, proposal preview, policy explanation,
  approvals, run history, workflows, memory, schedules, and a pause button
- One-time and recurring schedules, event triggers, priorities, quiet hours,
  queues, missed-run recovery, and notifications
- MCP client/server support and permissioned plugin manifests
- Direct API integrations preferred over browser automation
- Signed macOS app, setup wizard, model detection, updates, and rollback
- Homebrew, `pipx`, and `uv tool` distribution
- Remote worker nodes and mobile approval/takeover companion

## Immediate acceptance criteria

The next stable milestone must reliably complete an isolated fixture containing
navigation, typing, selection, scrolling, key presses, and a separately
approved form submission. Every action must be re-observed, policy evaluated,
bounded, and absent of private values in logs or artifacts.
