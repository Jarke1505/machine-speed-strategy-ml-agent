---
updated: 2026-12-17
owner: strategy-office
---

STATUS: PENDING_HUMAN_APPROVAL

# Planning product strategy (draft)

This draft was prepared by the strategy analyst agent for human review. It is not approved and must not be applied until a person accepts it.

## Direction

We help planners act on reliable, timely insight. This file is the strategy: changes are reviewed with the same discipline as code. This cycle focuses on trust. Keep severe incidents rare, make the first week for a new customer understandable, and keep daily planning fast enough to use.

Draft note: keep this direction. The additions below only sharpen execution for ML-predicted clusters in the new incoming batch.

## Goals

- Hold checkout and planning availability inside the published error budget.
- Raise week-one activation by simplifying first-project setup.
- Keep core planning interactions inside the latency target.
- Close critical access-control gaps before they become customer incidents.
- Advance roadmap items that repeat across accounts, not one-off requests.

### Proposed additions

Existing goals stay in place. Each addition is motivated by ML-predicted aggregates on the new unlabeled batch, not by historical label counts.

1. Prioritize the security cluster. Motivation: ML-predicted counts on the new unlabeled batch show 6 of 6 security signals as high urgency (100.0% of that predicted category; 6 of 18 signals overall). The motivation is that predicted cluster, not any one message and not the historical label counts.
2. Prioritize the onboarding cluster. Motivation: ML-predicted counts on the new unlabeled batch show 3 of 5 onboarding signals as high urgency (60.0% of that predicted category; 5 of 18 signals overall). The motivation is that predicted cluster, not any one message and not the historical label counts.
3. Prioritize the performance cluster. Motivation: ML-predicted counts on the new unlabeled batch show 2 of 3 performance signals as high urgency (66.7% of that predicted category; 3 of 18 signals overall). The motivation is that predicted cluster, not any one message and not the historical label counts.
4. No source-triage change. Motivation: no source crossed the ML-predicted concentration threshold on this batch.

Items intentionally left unchanged:
- reliability: 1 high-urgency signal out of 2 is not enough to add a goal in this draft.
- feature: 0 high-urgency signals out of 2 is not enough to add a goal in this draft.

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

## Signal evidence

The ML layer fits TF-IDF plus logistic regression on labeled history (data/signals.csv, 45 rows) with a stratified holdout, random_state 42. Those holdout scores describe the model. The goal changes below use ML-predicted labels on the new batch. The classifiers do not approve strategy.

- Historical category holdout: accuracy 0.4167, weighted F1 0.4611, on 12 held-out signals.
- Historical urgency holdout: accuracy 0.2500, weighted F1 0.2037, on 12 held-out signals.
- Incoming batch: 18 unlabeled rows. Prediction confidence: mean category probability 0.3595, mean urgency probability 0.5246; 0 of 18 rows are below the floors (category 0.30, urgency 0.45).

Findings copied from the ML layer:
- Evidence basis: ML-predicted labels on the new unlabeled batch (data/new_signals.csv). The scoring model was refit on all 45 labeled historical rows. Holdout metrics measure that model; they are not labels for this batch.
- Historical baseline comparison: labeled history has reliability as its largest category (10 of 45, 22.2%). The largest ML-predicted category on the new batch is security (6 of 18).
- 0 of 18 scored rows sit below a floor of 0.30 for category or 0.45 for urgency. Rows under the floor stay inside the ML-predicted counts and are flagged rather than relabeled.
- security is the largest category at 6 of 18 signals (33.3%).
- security has the strongest high-urgency cluster: 6 of 6 signals in that category are high urgency.
- 12 of 18 signals are high urgency. Strategy changes should cite these aggregates, not a single row.
- No source concentration crossed the anomaly threshold.

Estimated token cost is recorded in the audit log and checked against the budget cap before this draft is offered for review.

STATUS: PENDING_HUMAN_APPROVAL
