---
updated: 2026-11-03
owner: strategy-office
---

# Planning product strategy

## Direction
We help planners act on reliable, timely insight. This file is the strategy: changes are reviewed with the same discipline as code. This cycle focuses on trust. Keep severe incidents rare, make the first week for a new customer understandable, and keep daily planning fast enough to use.

## Goals
- Hold checkout and planning availability inside the published error budget.
- Raise week-one activation by simplifying first-project setup.
- Keep core planning interactions inside the latency target.
- Close critical access-control gaps before they become customer incidents.
- Advance roadmap items that repeat across accounts, not one-off requests.

## Guardrails
- Safety: do not propose disabling security controls, privacy protections, or production safeguards. Recommendations stay advisory.
- Least privilege: the agent may read this strategy file and the aggregated signal summary only. It must not receive credentials, production write access, or permission to apply changes.
- Human-in-the-loop: strategy updates require explicit human approval. The agent proposes drafts and cannot approve them.
- Auditability: every run must be reconstructable from the audit log, including inputs, model metrics, eval results, estimated cost, and disposition.
- Budget: estimated token cost must stay within the configured budget cap and must be recorded before a person reviews the draft.
- Evidence: do not treat a single anecdote as sufficient grounds for a strategy change. Cite aggregated weak signals from the ML layer.

## Agent Rules
- Read `strategy/strategy.md` and the ML aggregate summary before proposing a change.
- Propose one draft at a time and include the line `STATUS: PENDING_HUMAN_APPROVAL`.
- Explain which aggregated signals motivate each proposed change.
- Leave Guardrails intact or stricter. Never widen access or remove human approval.
- Stop when evals fail or estimated cost exceeds the budget cap. Do not route around a failed control.
- Use the offline fallback when no API key is configured. Do not invent metrics.
