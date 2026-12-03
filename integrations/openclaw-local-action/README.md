# OpenClaw Local Action Agent plugin

Native OpenClaw tool plugin that exposes one structured tool,
`local_browser_task`, while keeping Local Action Agent as the authority layer
and Screen Agent as the executor.

## Security boundary

- Tasks are sent over stdin, not process arguments.
- The subprocess uses an argument array with `shell: false`.
- Exactly one URL or title target is required.
- Live execution and consequential execution are separate owner-configured
  ceilings and both default to disabled.
- The Local Action Agent TOML policy remains authoritative for actions and
  domains.
- Raw stderr, browser state, secrets, typed values, and OpenClaw state are not
  returned or stored by this plugin.

## Develop

The package pins OpenClaw `2026.12.2` and carries a local Node 24 development
runtime because the Mac's default Node 22 is below OpenClaw's supported range.

```bash
npm install
npm run check
npm run plugin:validate
```

`npm audit --omit=dev` checks the shipped plugin dependencies separately from
OpenClaw's pinned development host. The production dependency set currently
reports zero known vulnerabilities.

The full local-model, Screen Agent, isolated-Chrome verification is launched
from the parent repository:

```bash
.venv/bin/python scripts/verify_local_browser_loop.py --runner openclaw-plugin
```

## Install locally

After reviewing the declared tool capability:

```bash
npm pack
npm run openclaw:node24 -- plugins install \
  ./danielmadden-openclaw-local-action-agent-0.1.0.tgz \
  --accept-capabilities
```

Configure the plugin with absolute `commandPath` and `policyPath` values. Keep
`allowExecution` and `allowConsequential` false until the isolated fixture has
passed through OpenClaw itself. Archive installation copies the reviewed plugin
into OpenClaw's extension state and avoids depending on the development tree or
its dev dependencies at runtime.
