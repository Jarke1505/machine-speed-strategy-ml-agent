---
audience: operations-leader
status: PENDING_HUMAN_APPROVAL
---

STATUS: PENDING_HUMAN_APPROVAL

# Executive brief

This packet prepares a decision. It does not apply one. Figures below are ML-predicted labels on the new unlabeled batch, set next to the labeled historical baseline. Evidence basis: `ml_predictions_on_new_signals`.

## Emerging shifts

Shifts below use ML-predicted labels on the incoming batch.

- Customer: activation pressure is 5 of 18 (27.8%), 3 high urgency on the new batch, against a historical 9 of 45 (20.0%), 4 high urgency. Feature demand is 2 of 18 (11.1%), 0 high urgency on the new batch, against a historical 9 of 45 (20.0%), 1 high urgency. Read this as the first-week experience versus the roadmap, not as a single account anecdote.
- Support: new batch 6 signals (33.3% of volume), 4 of 12 high-urgency (33.3%) (not anomalous). Historical baseline 12 signals (26.7% of volume), 8 of 17 high-urgency (47.1%). The support queue is the customer-facing load. A shift here is a coverage question, not a license to widen access.
- Team / Slack: new batch 6 signals (33.3% of volume), 5 of 12 high-urgency (41.7%) (not anomalous). Historical baseline 12 signals (26.7% of volume), 4 of 17 high-urgency (23.5%). Slack is the internal team channel.
- Team / meetings: new batch 3 signals (16.7% of volume), 1 of 12 high-urgency (8.3%) (not anomalous). Historical baseline 11 signals (24.4% of volume), 3 of 17 high-urgency (17.6%). Meetings mix team review and customer conversation.
- Operations: reliability is 2 of 18 (11.1%), 1 high urgency on the new batch, against a historical 10 of 45 (22.2%), 5 high urgency. Performance is 3 of 18 (16.7%), 2 high urgency on the new batch, against a historical 9 of 45 (20.0%), 2 high urgency. Historically reliability was the largest labeled category; use the comparison before moving the error-budget goal.
- Operations / metrics: new batch 3 signals (16.7% of volume), 2 of 12 high-urgency (16.7%) (not anomalous). Historical baseline 10 signals (22.2% of volume), 2 of 17 high-urgency (11.8%). Metrics are the operational telemetry, not a customer quote.

## Goals and operating priorities affected

Current goals:

- Hold checkout and planning availability inside the published error budget.
- Raise week-one activation by simplifying first-project setup.
- Keep core planning interactions inside the latency target.
- Close critical access-control gaps before they become customer incidents.
- Advance roadmap items that repeat across accounts, not one-off requests.

Affected priorities, from the predicted high-urgency ranking:
- Act now (human review): Close critical access-control gaps before they become customer incidents. Predicted security is 6 high-urgency of 6 (100.0%).
- Act now (human review): Raise week-one activation by simplifying first-project setup. Predicted onboarding is 3 high-urgency of 5 (60.0%).
- Wait: Keep core planning interactions inside the latency target. Predicted performance is 2 high-urgency of 3 (66.7%).
- Wait: Hold checkout and planning availability inside the published error budget. Predicted reliability is 1 high-urgency of 2 (50.0%).
- Wait: Advance roadmap items that repeat across accounts, not one-off requests. Predicted feature is 0 high-urgency of 2 (0.0%).

## Trade-offs

- Speed versus risk: pulling the roadmap forward while security and onboarding are the predicted high-urgency clusters trades delivery speed for access and activation risk. Hold feature scope until a person has reviewed that work.
- Cost versus coverage: a review of every source would cost more analyst time and cover more noise. The new batch did not clear the source-anomaly rule, so spend the review on the predicted clusters instead of a blanket queue program. The historical support concentration stays context, not a new staffing case.
- Model quality versus action: category holdout weighted F1 is 0.4611 and urgency holdout weighted F1 is 0.2037. Use the category clusters to choose the review. Treat predicted urgency as a queue flag, not as a confirmed severity.

## Act now versus wait

Act now means put the cluster on this week's human review. It does not mean change production, open access, or edit the live strategy file.

- Act now: review the ML-predicted security and onboarding clusters this week. The threshold is at least 3 high-urgency predictions and a high-urgency rate of at least 50.0%.
- Wait: performance, reliability, and feature. The predicted counts are too small, or the controls did not pass, to move the published goal.
- Wait on a source-wide triage program. No source on the new batch crossed the concentration rule.

## Human decision packet

### 1. ML signal evidence

- Historical holdout (33 train / 12 test, seed 42): category accuracy 0.4167, weighted F1 0.4611; urgency accuracy 0.2500, weighted F1 0.2037.
- Scored incoming rows: 18. Low-confidence rows: 0. Mean category probability 0.3595. Mean urgency probability 0.5246.
- Predicted high-urgency rows: 12 of 18.
- Evidence basis: ML-predicted labels on the new unlabeled batch (data/new_signals.csv). The scoring model was refit on all 45 labeled historical rows. Holdout metrics measure that model; they are not labels for this batch.
- Historical baseline comparison: labeled history has reliability as its largest category (10 of 45, 22.2%). The largest ML-predicted category on the new batch is security (6 of 18).
- 0 of 18 scored rows sit below a floor of 0.30 for category or 0.45 for urgency. Rows under the floor stay inside the ML-predicted counts and are flagged rather than relabeled.
- security is the largest category at 6 of 18 signals (33.3%).
- security has the strongest high-urgency cluster: 6 of 6 signals in that category are high urgency.
- 12 of 18 signals are high urgency. Strategy changes should cite these aggregates, not a single row.
- No source concentration crossed the anomaly threshold.

### 2. Agent recommendation

The agent recommends keeping the current direction and the written Guardrails, and adding review attention only where the new batch forms a predicted cluster. It does not recommend self-approval.
Pipeline disposition before a human decision: `PENDING_HUMAN_APPROVAL`.
- Recommend a human review of security (6 of 6 predicted high urgency).
- Recommend a human review of onboarding (3 of 5 predicted high urgency).
- Recommend no goal edit for performance (2 of 3 predicted high urgency).
- Recommend no goal edit for reliability (1 of 2 predicted high urgency).
- Recommend no goal edit for feature (0 of 2 predicted high urgency).

### 3. Guardrails and budget check

- Guardrails eval: PASS, score 1.0, 4/4 checks.
- Budget: estimated 3228 tokens, $0.003228 versus cap $1.0 (inside the cap). Billing: no_provider_call.
- Least privilege still holds: the agent reads strategy and aggregates only. It has no production write access and cannot approve.
- Sign the draft only when the guardrail line is PASS and the estimate is inside the cap. Otherwise reject it.
- Current disposition before sign-off: `PENDING_HUMAN_APPROVAL`.

### 4. Human sign-off

The agent cannot complete this section. Leave it pending until a person decides.

- Decision: Accept draft / Accept with edits / Reject
- Name:
- Date:
- Notes:

STATUS: PENDING_HUMAN_APPROVAL
