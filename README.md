# Machine-speed strategy agent

[🚀 Open Live Pitch Dashboard](https://jarke1505.github.io/machine-speed-strategy-ml-agent/outputs/pitch_dashboard.html)

Opens the interactive 60-second pitch (English/Finnish toggle), metrics, guardrails, FinOps cap, and business slides (`PENDING_HUMAN_APPROVAL`).

A small Python MVP for strategy as code. It is inspired by the RELEX talk "Leading at machine speed": keep strategy in a reviewable file, use ML to surface weak signals, and let an agent draft updates only inside explicit trust controls.

The agent proposes. It does not approve.

## How the pieces connect

`src/ml_layer.py` trains a reproducible baseline (`TfidfVectorizer` + `LogisticRegression`, stratified `train_test_split`) for `category` and `urgency` on the labeled history in `data/signals.csv`, and prints holdout accuracy, weighted F1, and a classification report. It then refits on all labeled rows and scores `data/new_signals.csv`, which has no labels. Category counts, high-urgency rows, and source trends for the draft come from those predictions. Historical label counts are printed only as a comparison. If the incoming file is missing or empty, the run says it is falling back to historical labels.

`src/agent_layer.py` reads `strategy/strategy.md` and that summary. It writes `outputs/proposed_strategy.md` and marks it `STATUS: PENDING_HUMAN_APPROVAL`. If `OPENAI_API_KEY` is set, it calls the chat completions API with the standard-library HTTP client. Otherwise it uses a deterministic offline draft. Set `STRATEGY_AGENT_MODE=offline` to force the offline path even when a key is present.

`src/guardrails_evals.py` checks the draft for the required sections and for the Guardrails that must stay in force: safety, least privilege, human approval, and auditability. It also rejects a fixture that weakens those rules, plus empty and malformed drafts. The report has `passed`, `checks`, and `score`.

`src/executive_brief.py` writes `outputs/executive_brief.md` for an operations leader: shifts in customer, support, team, and operational signals versus the historical baseline, which goals are affected, the speed-versus-risk and cost-versus-coverage trade-offs, and an act-now versus wait call. The packet separates ML evidence, the agent recommendation, the guardrail and budget check, and a blank human sign-off. It stays `STATUS: PENDING_HUMAN_APPROVAL`.

`src/visualize.py` writes `outputs/decision_loop.png` and `outputs/executive_signals.png`. It uses matplotlib when that library imports, and a simpler PIL drawing if matplotlib is missing or fails. The run continues either way.

`src/dashboard.py` reads the audit log, the proposed strategy, and the executive brief, then writes a self-contained `outputs/pitch_dashboard.html` for a 60-second walkthrough. Missing fields are shown as fallbacks. Open that file in a browser; it does not need a server.

`src/audit.py` writes `outputs/audit_log.json` with the timestamp, agent id, inputs, ML metrics, the scored-batch summary, eval results, `estimated_tokens`, `estimated_cost_usd`, the budget cap, the executive brief, chart paths, the pitch dashboard path, and the disposition (`PENDING_HUMAN_APPROVAL`, `BLOCKED_GUARDRAILS`, or `BLOCKED_BUDGET`).

## Layout

- `strategy/strategy.md` — current strategy, including metadata, Direction, Goals, Guardrails, and Agent Rules
- `data/signals.csv` — 45 labeled historical signals
- `data/new_signals.csv` — 18 unlabeled incoming signals (`id`, `source`, `text`)
- `src/` — ML, agent, evals, executive brief, charts, and audit
- `main.py` — runs the pipeline in order
- `outputs/` — draft strategy, executive brief, charts, pitch dashboard, and audit log

## Setup and run

Python 3.10 or newer.

```bash
python -m pip install -r requirements.txt
python main.py
```

Run both commands from this directory.

Optional environment variables:

- `OPENAI_API_KEY` — use the LLM drafter. Leave it unset for the offline draft.
- `OPENAI_MODEL` — defaults to `gpt-4o-mini`.
- `STRATEGY_AGENT_MODE=offline` — do not call the API.
- `STRATEGY_BUDGET_USD` — budget cap, default `1.0`.
- `STRATEGY_USD_PER_1K_TOKENS` — estimate rate, default `0.001`.

matplotlib and Pillow are optional. The checked-in requirements do not install them. If matplotlib is present it draws the executive charts; otherwise the run tries Pillow, and if both are unavailable it records that in the audit log and still writes the brief.

Offline runs do not call a paid API. `estimated_cost_usd` is still filled in, from provider token usage when the API returns it and otherwise from a character-length estimate, so the budget check always has a number to compare.

## Sample output

A clean offline run prints the historical holdout reports, the ML-predicted aggregates on the new batch, the historical comparison, and a closing summary. With `random_state` 42 that summary was:

- Category holdout accuracy `0.4167`, weighted F1 `0.4611` (12 labeled rows)
- Urgency holdout accuracy `0.2500`, weighted F1 `0.2037` (12 labeled rows)
- 18 new rows scored; evidence basis `ml_predictions_on_new_signals`
- Strongest predicted high-urgency cluster: `security` (6/6)
- No predicted source crossed the anomaly threshold (historical support concentration is comparison only)
- Guardrails eval `PASS`, score `1.00` (4/4)
- About `3228` estimated tokens, `$0.003228` against a `$1.00` cap, no provider call
- Disposition `PENDING_HUMAN_APPROVAL`

The holdout is small, so treat the scores as a quality check on the model. The draft cites the predicted batch, and it keeps `STATUS: PENDING_HUMAN_APPROVAL`. The live strategy file is not modified.
