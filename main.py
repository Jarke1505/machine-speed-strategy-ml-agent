"""Run the ML baseline, the strategy drafter, guardrail evals, and the audit log."""

from __future__ import annotations

from pathlib import Path

from src.agent_layer import propose_strategy
from src.audit import assemble_audit_record, estimate_usage, write_audit_log
from src.dashboard import write_pitch_dashboard
from src.executive_brief import write_executive_brief
from src.guardrails_evals import run_eval_suite
from src.ml_layer import analyze_signals
from src.visualize import render_executive_visuals


def main() -> int:
    root = Path(__file__).resolve().parent
    strategy_path = root / "strategy" / "strategy.md"
    signals_path = root / "data" / "signals.csv"
    incoming_path = root / "data" / "new_signals.csv"
    output_dir = root / "outputs"
    proposal_path = output_dir / "proposed_strategy.md"
    brief_path = output_dir / "executive_brief.md"
    audit_path = output_dir / "audit_log.json"
    output_dir.mkdir(parents=True, exist_ok=True)

    summary = analyze_signals(signals_path, incoming_path)
    agent_result = propose_strategy(strategy_path, summary)
    proposal_path.write_text(agent_result.proposal_markdown, encoding="utf-8", newline="\n")

    baseline = strategy_path.read_text(encoding="utf-8")
    eval_report = run_eval_suite(agent_result.proposal_markdown, baseline)
    finops = estimate_usage(
        inputs=[agent_result.prompt_text],
        output=agent_result.proposal_markdown,
        api_usage=agent_result.usage,
        mode=agent_result.mode,
    )
    record = assemble_audit_record(
        mode=agent_result.mode,
        model=agent_result.model,
        notes=agent_result.notes,
        summary=summary,
        eval_report=eval_report,
        finops=finops,
    )
    write_executive_brief(
        brief_path,
        strategy=baseline,
        summary=summary,
        eval_report=eval_report,
        finops=finops,
        disposition=record["disposition"],
    )
    visuals = render_executive_visuals(
        summary,
        output_dir,
        controls_pass=eval_report.get("passed") is True,
        within_budget=finops.get("within_budget") is True,
    )
    record["executive"] = {
        "brief": "outputs/executive_brief.md",
        "decision_loop": visuals["decision_loop"],
        "executive_signals": visuals["executive_signals"],
        "chart_renderer": visuals["renderer"],
        "notes": visuals["notes"],
        "chart_errors": visuals["errors"],
    }
    write_audit_log(audit_path, record)
    write_pitch_dashboard(output_dir)
    record["executive"]["pitch_dashboard"] = "outputs/pitch_dashboard.html"
    if "dashboard" not in record["modules"]:
        record["modules"].append("dashboard")
    write_audit_log(audit_path, record)
    _print_summary(summary, agent_result.mode, agent_result.model, agent_result.notes, eval_report, record)
    return 0


def _print_summary(
    summary: dict,
    mode: str,
    model: str,
    notes: str,
    eval_report: dict,
    record: dict,
) -> None:
    category = summary["models"]["category"]
    urgency = summary["models"]["urgency"]
    clusters = summary["aggregates"]["category_urgency"]
    if clusters:
        strongest = clusters[0]
        cluster_text = f"{strongest['category']} ({strongest['high_count']}/{strongest['count']})"
    else:
        cluster_text = "none"
    anomalies = summary["aggregates"]["source_anomalies"]
    if anomalies:
        anomaly_text = ", ".join(
            f"{row['source']} ({row['high_count']} of {summary['aggregates']['high_urgency_count']} high-urgency)"
            for row in anomalies
        )
    else:
        anomaly_text = "none"
    passed = eval_report["passed"]
    ok_count = sum(1 for check in eval_report["checks"] if check["ok"])
    check_count = len(eval_report["checks"])
    print("")
    print("=== Machine-speed strategy run ===")
    print(f"Historical signals: {summary['historical_rows']} labeled rows in data/signals.csv")
    print(
        f"New signals: {summary['incoming_rows']} scored from data/new_signals.csv "
        f"({summary['n_low_confidence']} below the confidence floors)"
    )
    print(f"Evidence basis: {summary['evidence_basis']}")
    print(f"Category holdout: accuracy {category['accuracy']:.4f} | weighted F1 {category['f1_weighted']:.4f}")
    print(f"Urgency holdout: accuracy {urgency['accuracy']:.4f} | weighted F1 {urgency['f1_weighted']:.4f}")
    print(f"Strongest ML-predicted high-urgency cluster: {cluster_text}")
    print(f"ML-predicted source anomalies: {anomaly_text}")
    print(f"Agent mode: {mode} ({model})")
    print(f"Agent note: {notes}")
    print("Proposal: outputs/proposed_strategy.md")
    print("Executive brief: outputs/executive_brief.md")
    print("Pitch dashboard: outputs/pitch_dashboard.html")
    print(f"Charts: outputs/decision_loop.png, outputs/executive_signals.png ({record['executive']['chart_renderer']})")
    print(
        f"Guardrails eval: {'PASS' if passed else 'FAIL'} | "
        f"score {eval_report['score']:.2f} | {ok_count}/{check_count} checks"
    )
    print(
        f"FinOps: {record['estimated_tokens']} estimated tokens | "
        f"${record['estimated_cost_usd']:.6f} | cap ${record['budget_cap_usd']:.2f} | "
        f"{record['billing']}"
    )
    print(f"Audit: outputs/audit_log.json")
    print(f"Disposition: {record['disposition']}")


if __name__ == "__main__":
    raise SystemExit(main())
