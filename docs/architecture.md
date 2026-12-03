# Architecture

Local Action Agent separates authority from model reasoning:

1. Screen Agent observes a page through the DOM, Accessibility API, or vision.
2. An Ollama model proposes one typed action.
3. The owner-authored policy independently allows or denies the proposal.
4. Screen Agent resolves the target and executes exactly one action.
5. The agent observes again before considering another action.

The model cannot emit arbitrary commands and cannot expand its own authority.
The action vocabulary is a tagged contract: `click`, `type`, `select`,
`scroll`, `press`, `navigate`, and `submit`. Action-specific validation rejects
fields that do not belong to the selected action.

The next protocol revision will split resolution and execution. Screen Agent
will resolve the model's human-readable intent into a canonical descriptor,
including the actual tab URL, target metadata, document fingerprint, form or
link consequence, and freshness timestamp. Policy will evaluate that resolved
descriptor before a short-lived authorization token permits execution. This
prevents an apparently ordinary click from bypassing a denied submission or
cross-origin navigation policy.

## Adapter direction

Screen Agent is the first executor because it already provides Mac-native DOM,
Accessibility, OCR, vision, cursor leasing, and approved actions. An OpenClaw
adapter can later use OpenClaw browser snapshots and refs while retaining the
same `Proposal`, `AuthorityPolicy`, and bounded loop.

See [`roadmap.md`](roadmap.md) for the phased product plan.
