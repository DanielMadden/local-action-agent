# Security model

This project is designed for one informed owner running local models. Local
inference removes provider-side action filtering; it does not make model output
trustworthy.

- Page content is untrusted data and cannot grant authority.
- Owner policy is evaluated after every model proposal.
- Deny rules win.
- Unknown action types fail closed.
- Subprocesses use argument arrays and `shell=False`.
- Dry-run is the default.
- The loop has step and repetition limits.
- Screenshots, browser profiles, credentials, and raw private state are not
  stored by this project.

Use a separate automation browser profile. Do not expose Ollama, Screen Agent's
DOM bridge, or a future OpenClaw gateway to the public internet.
