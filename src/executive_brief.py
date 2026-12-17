"""Business decision packet for an operations leader.

The brief turns ML-predicted aggregates into shifts, affected goals, trade-offs,
and an explicit act-now versus wait call. It does not approve the draft.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.guardrails_evals import extract_section

# Operating goals in strategy/strategy.md, tied to the category the model scores.
GOAL_BY_CATEGORY = {
    "reliability": "Hold checkout and planning availability inside the published error budget.",
    "onboarding": "Raise week-one activation by simplifying first-project setup.",
    "performance": "Keep core planning interactions inside the latency target.",
    "security": "Close critical access-control gaps before they become customer incidents.",
    "feature": "Advance roadmap items that repeat across accounts, not one-off requests.",
}

# A predicted cluster is "act now" only as a human review, and only when it is
# both large enough and mostly high urgency. Smaller clusters wait.
ACT_NOW_MIN_HIGH = 3
ACT_NOW_MIN_RATE = 0.5


def write_executive_brief(
    path: Path,
    *,
    strategy: str,
    summary: dict[str, Any],
    eval_report: dict[str, Any],
    finops: dict[str, Any],
    disposition: str,
) -> Path:
    """Write the human-decision packet. The status line stays pending."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        render_executive_brief(
            strategy=strategy,
            summary=summary,
            eval_report=eval_report,
            finops=finops,
            disposition=disposition,
        ),
        encoding="utf-8",
        newline="\n",
    )
    return path


def render_executive_brief(
    *,
    strategy: str,
    summary: dict[str, Any],
    eval_report: dict[str, Any],
    finops: dict[str, Any],
    disposition: str,
) -> str:
    priorities = build_priorities(summary, eval_report.get("passed") is True, finops.get("within_budget") is True)
    goals = extract_section(strategy, "Goals") or "(Goals section missing from strategy/strategy.md.)"
    lines = [
        "---",
        "audience: operations-leader",
        "status: PENDING_HUMAN_APPROVAL",
        "---",
        "",
        "STATUS: PENDING_HUMAN_APPROVAL",
        "",
        "# Executive brief",
        "",
        "This packet prepares a decision. It does not apply one. "
        "Figures below are ML-predicted labels on the new unlabeled batch, set next to the labeled historical baseline. "
        f"Evidence basis: `{summary['evidence_basis']}`.",
        "",
        "## Emerging shifts",
        "",
        *_shift_lines(summary),
        "",
        "## Goals and operating priorities affected",
        "",
        "Current goals:",
        "",
        goals,
        "",
        *_priority_lines(priorities),
        "",
        "## Trade-offs",
        "",
        *_tradeoff_lines(summary, priorities),
        "",
        "## Act now versus wait",
        "",
        "Act now means put the cluster on this week's human review. It does not mean change production, open access, or edit the live strategy file.",
        "",
        *_timing_lines(priorities, summary),
        "",
        "## Human decision packet",
        "",
        "### 1. ML signal evidence",
        "",
        *_evidence_lines(summary),
        "",
        "### 2. Agent recommendation",
        "",
        *_recommendation_lines(priorities, disposition),
        "",
        "### 3. Guardrails and budget check",
        "",
        *_control_lines(eval_report, finops, disposition),
        "",
        "### 4. Human sign-off",
        "",
        "The agent cannot complete this section. Leave it pending until a person decides.",
        "",
        "- Decision: Accept draft / Accept with edits / Reject",
        "- Name:",
        "- Date:",
        "- Notes:",
        "",
        "STATUS: PENDING_HUMAN_APPROVAL",
        "",
    ]
    return "\n".join(lines)


def build_priorities(summary: dict[str, Any], controls_pass: bool, within_budget: bool) -> list[dict[str, Any]]:
    """Rank categories by predicted high urgency and mark act-now versus wait."""
    rows = []
    for row in summary["aggregates"]["category_urgency"]:
        act_now = (
            controls_pass
            and within_budget
            and summary["evidence_basis"] == "ml_predictions_on_new_signals"
            and row["high_count"] >= ACT_NOW_MIN_HIGH
            and row["high_rate"] >= ACT_NOW_MIN_RATE
        )
        rows.append(
            {
                "category": row["category"],
                "count": row["count"],
                "high_count": row["high_count"],
                "high_rate": row["high_rate"],
                "goal": GOAL_BY_CATEGORY.get(row["category"], "No mapped operating goal."),
                "action": "act_now" if act_now else "wait",
            }
        )
    return rows


def _shift_lines(summary: dict[str, Any]) -> list[str]:
    predicted = _index(summary["aggregates"]["top_categories"])
    history = _index(summary["historical_baseline"]["top_categories"])
    history_n = int(summary["historical_baseline"]["n_rows"])
    new_n = int(summary["evidence_rows"])
    basis = summary["evidence_basis"]
    lead = (
        "Shifts below use ML-predicted labels on the incoming batch."
        if basis == "ml_predictions_on_new_signals"
        else "Falling back to historical labels because the incoming batch was not scored. Do not treat this as a new-batch shift."
    )
    return [
        lead,
        "",
        _customer_shift(predicted, history, history_n, new_n),
        _source_shift(
            "Support",
            "support",
            summary,
            "The support queue is the customer-facing load. A shift here is a coverage question, not a license to widen access.",
        ),
        _team_shift(summary),
        _operations_shift(predicted, history, history_n, new_n, summary),
    ]


def _customer_shift(
    predicted: dict[str, dict[str, Any]],
    history: dict[str, dict[str, Any]],
    history_n: int,
    new_n: int,
) -> str:
    onboarding = _pair("onboarding", predicted, history, history_n, new_n, include_name=False)
    feature = _pair("feature", predicted, history, history_n, new_n, include_name=False)
    return (
        f"- Customer: activation pressure is {onboarding}. "
        f"Feature demand is {feature}. "
        "Read this as the first-week experience versus the roadmap, not as a single account anecdote."
    )


def _source_shift(title: str, source: str, summary: dict[str, Any], gloss: str) -> str:
    new = _source_row(summary["aggregates"].get("source_trends", []), source)
    old = _source_row(summary["historical_baseline"].get("source_trends", []), source)
    new_text = _source_phrase(new, summary["aggregates"]["high_urgency_count"])
    old_text = _source_phrase(old, summary["historical_baseline"]["high_urgency_count"])
    anomaly = "anomalous" if new and new["anomalous"] else "not anomalous"
    return f"- {title}: new batch {new_text} ({anomaly}). Historical baseline {old_text}. {gloss}"


def _team_shift(summary: dict[str, Any]) -> str:
    slack = _source_shift("Team / Slack", "slack", summary, "Slack is the internal team channel.")
    meeting = _source_shift("Team / meetings", "meeting", summary, "Meetings mix team review and customer conversation.")
    # _source_shift already returns a bullet. Keep both.
    return slack + "\n" + meeting


def _operations_shift(
    predicted: dict[str, dict[str, Any]],
    history: dict[str, dict[str, Any]],
    history_n: int,
    new_n: int,
    summary: dict[str, Any],
) -> str:
    reliability = _pair("reliability", predicted, history, history_n, new_n, include_name=False)
    performance = _pair("performance", predicted, history, history_n, new_n, include_name=False)
    metrics = _source_shift(
        "Operations / metrics",
        "metrics",
        summary,
        "Metrics are the operational telemetry, not a customer quote.",
    )
    return (
        f"- Operations: reliability is {reliability}. Performance is {performance}. "
        "Historically reliability was the largest labeled category; use the comparison before moving the error-budget goal.\n"
        + metrics
    )


def _priority_lines(priorities: list[dict[str, Any]]) -> list[str]:
    if not priorities:
        return ["No predicted categories were available, so no goal is marked affected."]
    lines = ["Affected priorities, from the predicted high-urgency ranking:"]
    for row in priorities:
        timing = "Act now (human review)" if row["action"] == "act_now" else "Wait"
        lines.append(
            f"- {timing}: {row['goal']} "
            f"Predicted {row['category']} is {row['high_count']} high-urgency of {row['count']} "
            f"({_pct(row['high_rate'])})."
        )
    return lines


def _tradeoff_lines(summary: dict[str, Any], priorities: list[dict[str, Any]]) -> list[str]:
    acting = [row["category"] for row in priorities if row["action"] == "act_now"]
    acting_text = _english_list(acting) if acting else "no category"
    urgency_f1 = summary["models"]["urgency"]["f1_weighted"]
    category_f1 = summary["models"]["category"]["f1_weighted"]
    return [
        f"- Speed versus risk: pulling the roadmap forward while {acting_text} "
        f"{'is' if len(acting) == 1 else 'are'} the predicted high-urgency "
        f"{'cluster' if len(acting) == 1 else 'clusters'} trades delivery speed for access and activation risk. "
        "Hold feature scope until a person has reviewed that work.",
        "- Cost versus coverage: a review of every source would cost more analyst time and cover more noise. The new batch did not clear the source-anomaly rule, so spend the review on the predicted clusters instead of a blanket queue program. The historical support concentration stays context, not a new staffing case.",
        f"- Model quality versus action: category holdout weighted F1 is {category_f1:.4f} and urgency holdout weighted F1 is {urgency_f1:.4f}. Use the category clusters to choose the review. Treat predicted urgency as a queue flag, not as a confirmed severity.",
    ]


def _timing_lines(priorities: list[dict[str, Any]], summary: dict[str, Any]) -> list[str]:
    act = [row for row in priorities if row["action"] == "act_now"]
    wait = [row for row in priorities if row["action"] == "wait"]
    lines = []
    if summary["evidence_basis"] != "ml_predictions_on_new_signals":
        lines.append("- Wait on every goal change. This run fell back to historical labels, so there is no new scored batch to act on.")
    if act:
        lines.append(
            f"- Act now: review the ML-predicted {_english_list([row['category'] for row in act])} "
            f"{'cluster' if len(act) == 1 else 'clusters'} this week. "
            f"The threshold is at least {ACT_NOW_MIN_HIGH} high-urgency predictions and a high-urgency rate of at least {_pct(ACT_NOW_MIN_RATE)}."
        )
    else:
        lines.append("- Act now: nothing cleared the cluster threshold. Do not open a new operating priority from this batch.")
    if wait:
        lines.append(
            f"- Wait: {_english_list([row['category'] for row in wait])}. "
            "The predicted counts are too small, or the controls did not pass, to move the published goal."
        )
    if not summary["aggregates"]["source_anomalies"]:
        lines.append("- Wait on a source-wide triage program. No source on the new batch crossed the concentration rule.")
    return lines


def _evidence_lines(summary: dict[str, Any]) -> list[str]:
    category = summary["models"]["category"]
    urgency = summary["models"]["urgency"]
    lines = [
        f"- Historical holdout ({category['n_train']} train / {category['n_test']} test, seed {summary['random_state']}): category accuracy {category['accuracy']:.4f}, weighted F1 {category['f1_weighted']:.4f}; urgency accuracy {urgency['accuracy']:.4f}, weighted F1 {urgency['f1_weighted']:.4f}.",
        f"- Scored incoming rows: {summary['incoming_rows']}. Low-confidence rows: {summary['n_low_confidence']}. Mean category probability {summary['mean_category_confidence']}. Mean urgency probability {summary['mean_urgency_confidence']}.",
        f"- Predicted high-urgency rows: {summary['aggregates']['high_urgency_count']} of {summary['evidence_rows']}.",
    ]
    for finding in summary["aggregates"]["findings"]:
        lines.append(f"- {finding}")
    return lines


def _recommendation_lines(priorities: list[dict[str, Any]], disposition: str) -> list[str]:
    lines = [
        "The agent recommends keeping the current direction and the written Guardrails, and adding review attention only where the new batch forms a predicted cluster. It does not recommend self-approval.",
        f"Pipeline disposition before a human decision: `{disposition}`.",
    ]
    for row in priorities:
        if row["action"] == "act_now":
            lines.append(f"- Recommend a human review of {row['category']} ({row['high_count']} of {row['count']} predicted high urgency).")
        else:
            lines.append(f"- Recommend no goal edit for {row['category']} ({row['high_count']} of {row['count']} predicted high urgency).")
    return lines


def _control_lines(eval_report: dict[str, Any], finops: dict[str, Any], disposition: str) -> list[str]:
    ok_count = sum(1 for check in eval_report.get("checks", []) if check.get("ok"))
    check_count = len(eval_report.get("checks", []))
    budget = "inside" if finops.get("within_budget") else "over"
    return [
        f"- Guardrails eval: {'PASS' if eval_report.get('passed') else 'FAIL'}, score {eval_report.get('score')}, {ok_count}/{check_count} checks.",
        f"- Budget: estimated {finops.get('estimated_tokens')} tokens, ${finops.get('estimated_cost_usd')} versus cap ${finops.get('budget_cap_usd')} ({budget} the cap). Billing: {finops.get('billing')}.",
        "- Least privilege still holds: the agent reads strategy and aggregates only. It has no production write access and cannot approve.",
        "- Sign the draft only when the guardrail line is PASS and the estimate is inside the cap. Otherwise reject it.",
        f"- Current disposition before sign-off: `{disposition}`.",
    ]


def _pair(
    category: str,
    predicted: dict[str, dict[str, Any]],
    history: dict[str, dict[str, Any]],
    history_n: int,
    new_n: int,
    *,
    include_name: bool = True,
) -> str:
    new = predicted.get(category)
    old = history.get(category)
    new_text = (
        f"{new['count']} of {new_n} ({_pct(new['share'])}), {new['high_count']} high urgency"
        if new
        else f"0 of {new_n}"
    )
    old_text = (
        f"{old['count']} of {history_n} ({_pct(old['share'])}), {old['high_count']} high urgency"
        if old
        else f"0 of {history_n}"
    )
    prefix = f"{category} " if include_name else ""
    return f"{prefix}{new_text} on the new batch, against a historical {old_text}"


def _english_list(items: list[str]) -> str:
    if not items:
        return "none"
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _source_row(rows: list[dict[str, Any]], source: str) -> dict[str, Any] | None:
    for row in rows:
        if row.get("source") == source:
            return row
    return None


def _source_phrase(row: dict[str, Any] | None, high_total: int) -> str:
    if row is None:
        return "has no rows"
    return (
        f"{row['volume']} signals ({_pct(row['volume_share'])} of volume), "
        f"{row['high_count']} of {high_total} high-urgency ({_pct(row['high_share'])})"
    )


def _index(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row["category"]): row for row in rows}


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"
