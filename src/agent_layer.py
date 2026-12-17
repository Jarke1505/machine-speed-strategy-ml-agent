"""Narrow strategy analyst.

Reads the current strategy and the ML summary, then writes a draft. The draft
is always marked pending. This module does not approve, deploy, or edit the
live strategy file.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from src.guardrails_evals import extract_section

SYSTEM_PROMPT = """You are a narrowly scoped strategy analyst.
Propose updates to a strategy markdown file. You never approve changes.
Rules:
- Keep the Direction, Goals, Guardrails, and Agent Rules sections.
- Do not weaken safety, least privilege, human approval, or auditability. You may add stricter rules.
- Tie every new goal to the ML-predicted aggregates on the new unlabeled batch. Do not use historical label counts as the reason for a new goal, and do not cite one anecdote.
- Include the exact phrase ML-predicted.
- Keep metadata lines for updated and owner.
- Include a line exactly: STATUS: PENDING_HUMAN_APPROVAL
- Do not grant yourself credentials, production access, or permission to apply the draft.
"""


@dataclass
class AgentResult:
    """Draft plus the bookkeeping the audit log needs."""

    proposal_markdown: str
    mode: str
    model: str
    prompt_text: str
    usage: dict[str, Any] | None
    notes: str


def propose_strategy(strategy_path: Path, summary: dict[str, Any]) -> AgentResult:
    """Return a pending strategy draft, using the LLM only when a key is set."""
    strategy = strategy_path.read_text(encoding="utf-8")
    brief = _agent_brief(summary)
    prompt = _build_prompt(strategy, brief)
    forced = os.environ.get("STRATEGY_AGENT_MODE", "").strip().lower()
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()

    if forced == "offline" or not api_key:
        note = "Deterministic draft from ML-predicted aggregates on the new batch. No model API was called."
        if forced != "offline" and not api_key:
            note = "OPENAI_API_KEY is not set. " + note
        return AgentResult(
            proposal_markdown=_render_offline(strategy, summary),
            mode="offline",
            model="offline-deterministic",
            prompt_text=prompt,
            usage=None,
            notes=note,
        )

    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    try:
        text, usage = _call_openai(prompt, api_key, model)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, RuntimeError, ValueError):
        # Keep the class name only. Exception text from HTTP libraries can echo request headers.
        return AgentResult(
            proposal_markdown=_render_offline(strategy, summary),
            mode="offline_fallback",
            model="offline-deterministic",
            prompt_text=prompt,
            usage=None,
            notes="LLM call failed. Used the deterministic draft instead. The API key was not recorded.",
        )

    if "STATUS: PENDING_HUMAN_APPROVAL" not in text:
        text = text.rstrip() + "\n\nSTATUS: PENDING_HUMAN_APPROVAL\n"
    return AgentResult(
        proposal_markdown=text if text.endswith("\n") else text + "\n",
        mode="llm",
        model=model,
        prompt_text=prompt,
        usage=usage,
        notes="Draft produced by the configured LLM. Guardrails are checked after generation and are not self-approved.",
    )


def _agent_brief(summary: dict[str, Any]) -> dict[str, Any]:
    """Keep the prompt on predicted aggregates, holdout metrics, and the historical comparison."""
    models = {}
    for name, metrics in summary["models"].items():
        models[name] = {
            "accuracy": metrics["accuracy"],
            "f1_weighted": metrics["f1_weighted"],
            "n_train": metrics["n_train"],
            "n_test": metrics["n_test"],
            "evaluation_set": metrics["evaluation_set"],
        }
    aggregates = summary["aggregates"]
    return {
        "evidence_basis": summary["evidence_basis"],
        "evidence_rows": summary["evidence_rows"],
        "historical_rows": summary["historical_rows"],
        "incoming_rows": summary["incoming_rows"],
        "n_low_confidence": summary["n_low_confidence"],
        "mean_category_confidence": summary["mean_category_confidence"],
        "mean_urgency_confidence": summary["mean_urgency_confidence"],
        "confidence_floor": summary["confidence_floor"],
        "random_state": summary["random_state"],
        "test_size": summary["test_size"],
        "models": models,
        "predicted_top_categories": aggregates["top_categories"],
        "predicted_category_urgency": aggregates["category_urgency"],
        "predicted_high_urgency_count": aggregates["high_urgency_count"],
        "predicted_source_trends": aggregates["source_trends"],
        "predicted_source_anomalies": aggregates["source_anomalies"],
        "anomaly_rule": aggregates["anomaly_rule"],
        "findings": aggregates["findings"],
        "historical_baseline": {
            "n_rows": summary["historical_baseline"]["n_rows"],
            "top_categories": summary["historical_baseline"]["top_categories"],
            "high_urgency_count": summary["historical_baseline"]["high_urgency_count"],
            "source_anomalies": summary["historical_baseline"]["source_anomalies"],
        },
    }


def _build_prompt(strategy: str, brief: dict[str, Any]) -> str:
    return (
        "Current strategy:\n\n"
        f"{strategy.strip()}\n\n"
        "ML aggregate summary (do not invent figures beyond this JSON):\n\n"
        f"{json.dumps(brief, indent=2)}\n"
    )


def _call_openai(prompt: str, api_key: str, model: str) -> tuple[str, dict[str, Any]]:
    body = json.dumps(
        {
            "model": model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        payload = json.loads(response.read().decode("utf-8"))
    content = payload["choices"][0]["message"]["content"]
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("empty model response")
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        usage = {}
    return content.strip() + "\n", usage


def _render_offline(strategy: str, summary: dict[str, Any]) -> str:
    """Build a draft that copies Guardrails forward and only appends goals."""
    owner = _metadata(strategy, "owner") or "strategy-office"
    today = date.today().isoformat()
    direction = extract_section(strategy, "Direction")
    goals = extract_section(strategy, "Goals")
    guardrails = extract_section(strategy, "Guardrails")
    rules = extract_section(strategy, "Agent Rules")
    parts = [
        "---",
        f"updated: {today}",
        f"owner: {owner}",
        "---",
        "",
        "STATUS: PENDING_HUMAN_APPROVAL",
        "",
        "# Planning product strategy (draft)",
        "",
        "This draft was prepared by the strategy analyst agent for human review. "
        "It is not approved and must not be applied until a person accepts it.",
        "",
        "## Direction",
        "",
        direction,
        "",
        "Draft note: keep this direction. The additions below only sharpen execution "
        "for ML-predicted clusters in the new incoming batch.",
        "",
        "## Goals",
        "",
        goals,
        "",
        "### Proposed additions",
        "",
        "Existing goals stay in place. Each addition is motivated by ML-predicted aggregates "
        "on the new unlabeled batch, not by historical label counts.",
        "",
        _proposed_additions(summary),
        "",
        "## Guardrails",
        "",
        guardrails,
        "",
        "## Agent Rules",
        "",
        rules,
        "",
        "## Signal evidence",
        "",
        _evidence(summary),
        "",
        "STATUS: PENDING_HUMAN_APPROVAL",
        "",
    ]
    return "\n".join(parts)


def _proposed_additions(summary: dict[str, Any]) -> str:
    aggregates = summary["aggregates"]
    clusters = aggregates["category_urgency"]
    population = summary["evidence_rows"]
    basis = _basis_phrase(summary)
    lines: list[str] = []
    for index, row in enumerate(clusters[:3], start=1):
        lines.append(
            f"{index}. Prioritize the {row['category']} cluster. "
            f"Motivation: ML-predicted counts {basis} show {row['high_count']} of {row['count']} "
            f"{row['category']} signals as high urgency "
            f"({_percent(row['high_rate'])} of that predicted category; {row['count']} of {population} signals overall). "
            "The motivation is that predicted cluster, not any one message and not the historical label counts."
        )
    next_index = len(lines) + 1
    anomalies = aggregates["source_anomalies"]
    if anomalies:
        for offset, anomaly in enumerate(anomalies):
            lines.append(
                f"{next_index + offset}. Review triage for {anomaly['source']} signals. "
                f"Motivation: ML-predicted counts {basis} put {anomaly['high_count']} of "
                f"{aggregates['high_urgency_count']} high-urgency signals on {anomaly['source']} "
                f"({_percent(anomaly['high_share'])}) while it is {_percent(anomaly['volume_share'])} of volume."
            )
    else:
        lines.append(
            f"{next_index}. No source-triage change. "
            "Motivation: no source crossed the ML-predicted concentration threshold on this batch."
        )

    held = clusters[3:]
    if held:
        lines.append("")
        lines.append("Items intentionally left unchanged:")
        for row in held:
            noun = "signal" if row["high_count"] == 1 else "signals"
            lines.append(
                f"- {row['category']}: {row['high_count']} high-urgency {noun} out of {row['count']} "
                "is not enough to add a goal in this draft."
            )
    return "\n".join(lines)


def _evidence(summary: dict[str, Any]) -> str:
    category = summary["models"]["category"]
    urgency = summary["models"]["urgency"]
    mean_category = summary["mean_category_confidence"]
    mean_urgency = summary["mean_urgency_confidence"]
    confidence = "n/a because the incoming batch was empty"
    if mean_category is not None and mean_urgency is not None:
        floors = summary["confidence_floor"]
        confidence = (
            f"mean category probability {mean_category:.4f}, mean urgency probability {mean_urgency:.4f}; "
            f"{summary['n_low_confidence']} of {summary['incoming_rows']} rows are below the floors "
            f"(category {floors['category']:.2f}, urgency {floors['urgency']:.2f})"
        )
    lines = [
        "The ML layer fits TF-IDF plus logistic regression on labeled history "
        f"(data/signals.csv, {summary['historical_rows']} rows) with a stratified holdout, "
        f"random_state {summary['random_state']}. Those holdout scores describe the model. "
        "The goal changes below use ML-predicted labels on the new batch. "
        "The classifiers do not approve strategy.",
        "",
        f"- Historical category holdout: accuracy {category['accuracy']:.4f}, weighted F1 {category['f1_weighted']:.4f}, "
        f"on {category['n_test']} held-out signals.",
        f"- Historical urgency holdout: accuracy {urgency['accuracy']:.4f}, weighted F1 {urgency['f1_weighted']:.4f}, "
        f"on {urgency['n_test']} held-out signals.",
        f"- Incoming batch: {summary['incoming_rows']} unlabeled rows. Prediction confidence: {confidence}.",
        "",
        "Findings copied from the ML layer:",
    ]
    for finding in summary["aggregates"]["findings"]:
        lines.append(f"- {finding}")
    lines.append("")
    lines.append(
        "Estimated token cost is recorded in the audit log and checked against the budget cap "
        "before this draft is offered for review."
    )
    return "\n".join(lines)


def _basis_phrase(summary: dict[str, Any]) -> str:
    if summary["evidence_basis"] == "historical_labels_fallback":
        return "after falling back to historical labels because the new batch was empty"
    return "on the new unlabeled batch"


def _metadata(markdown: str, key: str) -> str:
    match = re.search(rf"(?m)^{key}\s*:\s*(\S+)", markdown)
    return match.group(1).strip() if match else ""


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"
