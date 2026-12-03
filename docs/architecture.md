# Architecture

Local Action Agent separates authority from model reasoning:

1. Screen Agent observes a page through the DOM, Accessibility API, or vision.
2. An Ollama model proposes one typed action.
3. The owner-authored policy independently allows or denies the proposal.
4. Screen Agent resolves the target and executes exactly one action.
5. The agent observes again before considering another action.

The model cannot emit arbitrary commands and cannot expand its own authority.
The initial action vocabulary intentionally contains only `click`. Additional
typed actions will be added with policy and executor tests.

## Adapter direction

Screen Agent is the first executor because it already provides Mac-native DOM,
Accessibility, OCR, vision, cursor leasing, and approved actions. An OpenClaw
adapter can later use OpenClaw browser snapshots and refs while retaining the
same `Proposal`, `AuthorityPolicy`, and bounded loop.
