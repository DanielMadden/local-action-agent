# Security model

This project is designed for one informed owner running local models. Local
inference removes provider-side action filtering; it does not make model output
trustworthy.

- Page content is untrusted data and cannot grant authority.
- Owner policy is evaluated after every model proposal.
- Deny rules win.
- Unknown action types fail closed.
- Typed values are excluded from repetition signatures and Screen Agent's
  pending registry, results, traces, and artifacts.
- Form submission is a separate consequential capability.
- Subprocesses use argument arrays and `shell=False`.
- Dry-run is the default.
- The loop has step and repetition limits.
- Screenshots, browser profiles, credentials, and raw private state are not
  stored by this project.

Use a separate automation browser profile. Do not expose Ollama, Screen Agent's
DOM bridge, or a future OpenClaw gateway to the public internet.

The current bridge does not accept passwords, one-time codes, payment data,
tokens, seed phrases, or private keys. A future secret path will use named
Keychain references resolved directly by the executor without model access.
