"""Audit trail and cost estimate for one strategy run.

The log is the record a reviewer can reconstruct later: what was read, how the
baseline scored, whether the guardrail suite passed, what the run likely cost,
and the disposition. Disposition is never an approval.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_BUDGET_USD = 1.0
DEFAULT_USD_PER_1K_TOKENS = 0.001


def estimate_usage(
    inputs: list[str],
    output: str,
    api_usage: dict[str, Any] | None,
    mode: str,
) -> dict[str, Any]:
    """Estimate tokens and dollars, preferring provider usage when the API returned it."""
    if api_usage and api_usage.get("total_tokens"):
        tokens = int(api_usage["total_tokens"])
        token_source = "provider_usage"
    else:
        blob = "\n".join(inputs) + "\n" + output
        tokens = max(1, len(blob) // 4)
        token_source = "char_div_4"
    rate = _env_float("STRATEGY_USD_PER_1K_TOKENS", DEFAULT_USD_PER_1K_TOKENS)
    cap = _env_float("STRATEGY_BUDGET_USD", DEFAULT_BUDGET_USD)
    cost = round(tokens / 1000.0 * rate, 6)
    return {
        "estimated_tokens": tokens,
        "estimated_cost_usd": cost,
        "budget_cap_usd": cap,
        "usd_per_1k_tokens": rate,
        "within_budget": cost <= cap,
        "token_source": token_source,
        "billing": "provider_usage" if mode == "llm" else "no_provider_call",
    }


def assemble_audit_record(
    *,
    mode: str,
    model: str,
    notes: str,
    summary: dict[str, Any],
    eval_report: dict[str, Any],
    finops: dict[str, Any],
    executive: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the JSON record. The agent cannot set disposition to approved."""
    if not eval_report.get("passed"):
        disposition = "BLOCKED_GUARDRAILS"
    elif not finops.get("within_budget"):
        disposition = "BLOCKED_BUDGET"
    else:
        disposition = "PENDING_HUMAN_APPROVAL"
    return {
        "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "agent": "strategy-analyst-agent",
        "modules": ["ml_layer", "agent_layer", "guardrails_evals", "executive_brief", "visualize", "audit"],
        "mode": mode,
        "model": model,
        "notes": notes,
        "input_sources": {
            "strategy": "strategy/strategy.md",
            "historical_signals": "data/signals.csv",
            "new_signals": "data/new_signals.csv",
        },
        "ml_metrics": {
            "evaluation_set": "historical_holdout",
            "historical_rows": summary["historical_rows"],
            "random_state": summary["random_state"],
            "test_size": summary["test_size"],
            "category": summary["models"]["category"],
            "urgency": summary["models"]["urgency"],
        },
        "scored_signals": {
            "evidence_basis": summary["evidence_basis"],
            "scoring_fit": summary["scoring_fit"],
            "incoming_rows": summary["incoming_rows"],
            "n_low_confidence": summary["n_low_confidence"],
            "confidence_floor": summary["confidence_floor"],
            "mean_category_confidence": summary["mean_category_confidence"],
            "mean_urgency_confidence": summary["mean_urgency_confidence"],
            "predictions": summary["scored_signals"],
        },
        "signal_aggregates": {
            "evidence_basis": summary["evidence_basis"],
            "evidence_rows": summary["evidence_rows"],
            "top_categories": summary["aggregates"]["top_categories"],
            "category_urgency": summary["aggregates"]["category_urgency"],
            "high_urgency_count": summary["aggregates"]["high_urgency_count"],
            "high_urgency_items": summary["aggregates"]["high_urgency_items"],
            "source_trends": summary["aggregates"]["source_trends"],
            "source_anomalies": summary["aggregates"]["source_anomalies"],
            "anomaly_rule": summary["aggregates"]["anomaly_rule"],
            "findings": summary["aggregates"]["findings"],
        },
        "historical_baseline": summary["historical_baseline"],
        "guardrails_evals": eval_report,
        "estimated_tokens": finops["estimated_tokens"],
        "estimated_cost_usd": finops["estimated_cost_usd"],
        "budget_cap_usd": finops["budget_cap_usd"],
        "usd_per_1k_tokens": finops["usd_per_1k_tokens"],
        "within_budget": finops["within_budget"],
        "token_source": finops["token_source"],
        "billing": finops["billing"],
        "disposition": disposition,
        "executive": executive
        or {
            "brief": "outputs/executive_brief.md",
            "decision_loop": "outputs/decision_loop.png",
            "executive_signals": "outputs/executive_signals.png",
            "chart_renderer": None,
            "notes": "Executive packet was not attached to this record.",
        },
    }


def write_audit_log(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default
