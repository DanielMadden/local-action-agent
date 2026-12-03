# Local Action Agent instructions

- Read `README.md`, `docs/architecture.md`, and `docs/security.md` before edits.
- Keep the runtime local-first and provider-independent.
- The owner policy, not model output, grants action authority.
- Never accept raw shell commands from a model.
- Build subprocess calls as argument arrays with `shell=False`.
- Keep dry-run as the default and execute one UI action per observation.
- Never commit secrets, browser profiles, screenshots, cookies, tokens, or raw
  private application state.
- Add tests for policy and parsing changes before live UI integration.
- Test live behavior only against fixtures or deliberately isolated accounts.
