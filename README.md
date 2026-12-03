# Local Action Agent

Local-first browser automation where the computer owner defines the action
policy. Ollama supplies planning; Screen Agent supplies observable, bounded Mac
browser control.

This project does not ask a hosted provider to approve an owner-authorized
workflow. It also does not trust a model to grant itself permissions.

## Current release

The current development release provides:

- Ollama planner support
- strict JSON action proposals
- owner-authored TOML policy
- exact domain allow/deny rules
- dry-run by default
- Screen Agent DOM/Accessibility/vision/cursor adapters
- one action per observation
- step and repeated-action limits
- typed click, type, select, scroll, press, navigate, and submit proposals
- separate consequential approval for submission
- no shell command surface exposed to the model

Screen Agent's DOM bridge now executes the typed browser actions. Uploads,
downloads, messages, and shell tools remain future capabilities requiring their
own typed policies and tests.

## Requirements

- macOS
- Python 3.11+
- Ollama running locally
- [Screen Agent](https://github.com/DanielMadden/screen-agent)
- Screen Agent's Chrome DOM bridge for DOM-backed browser control

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp config/policy.example.toml config/policy.toml
local-action-agent --policy config/policy.toml check
```

Start the Screen Agent DOM bridge in another terminal and load its unpacked
Chrome extension as documented in Screen Agent.

## Dry-run

```bash
local-action-agent --policy config/policy.toml run \
  "Click the test button" \
  --target-url "http://localhost:8000/fixtures/safe-click-fixture.html"
```

The default invocation observes and proposes one policy-approved action without
executing it.

## Execute a bounded task

```bash
local-action-agent --policy config/policy.toml run \
  "Click the test button" \
  --target-url "http://localhost:8000/fixtures/safe-click-fixture.html" \
  --execute
```

`--execute` authorizes this run to execute actions that also pass the owner
policy. It does not override denied actions or domains.

## Why policy is separate from the model

Models can refuse legitimate work, but they can also misunderstand instructions
or follow hostile text embedded in a webpage. Local Action Agent solves both
problems by making the owner's policy authoritative. The model chooses how to
advance the task; code decides whether that action is within the authority the
owner granted.

See [`docs/architecture.md`](docs/architecture.md) and
[`docs/security.md`](docs/security.md). The complete phased product plan is in
[`docs/roadmap.md`](docs/roadmap.md).

Submission requires both `--execute` and `--approve-consequential`. Ordinary
execution permission never silently expands into submission authority.

## Full local-model browser verification

With Ollama running and `qwen3-coder:30b` installed, this launches an isolated
Chrome profile and local fixture, injects Screen Agent's real DOM bridge, and
lets the local model type, select, scroll, submit, re-observe, and finish:

```bash
.venv/bin/python scripts/verify_local_browser_loop.py
```

The harness exits successfully only when the agent reports `complete` and CDP
independently verifies the expected field values, selection, scroll position,
and completion state. It does not use the user's normal Chrome profile.

To run the same real local-model loop through the OpenClaw plugin runtime:

```bash
.venv/bin/python scripts/verify_local_browser_loop.py --runner openclaw-plugin
```

## OpenClaw integration

[`integrations/openclaw-local-action`](integrations/openclaw-local-action)
contains a native OpenClaw tool plugin. It gives an OpenClaw workspace one
schema-bound `local_browser_task` tool while preserving this project's policy
checks and Screen Agent's bounded execution. Tasks use stdin so their contents
do not appear in the child process argument list.

## License

MIT
