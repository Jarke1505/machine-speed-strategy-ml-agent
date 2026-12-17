"""Single-page pitch dashboard built from the files a run just wrote.

The page is self-contained HTML. Missing audit fields become an explicit
fallback instead of a crash, so a partial run can still be shown.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from src.executive_brief import ACT_NOW_MIN_HIGH, ACT_NOW_MIN_RATE

DASHBOARD_NAME = "pitch_dashboard.html"


def write_pitch_dashboard(output_dir: Path) -> Path:
    """Read the run artifacts and write outputs/pitch_dashboard.html."""
    output_dir.mkdir(parents=True, exist_ok=True)
    audit = _read_json(output_dir / "audit_log.json")
    proposal = _read_text(output_dir / "proposed_strategy.md")
    brief = _read_text(output_dir / "executive_brief.md")
    view = _view_model(audit, proposal, brief)
    path = output_dir / DASHBOARD_NAME
    path.write_text(_render(view), encoding="utf-8", newline="\n")
    return path


def _view_model(audit: dict[str, Any], proposal: str, brief: str) -> dict[str, Any]:
    category = _dig(audit, "ml_metrics", "category", default={})
    urgency = _dig(audit, "ml_metrics", "urgency", default={})
    aggregates = _dig(audit, "signal_aggregates", default={})
    history = _dig(audit, "historical_baseline", default={})
    scored = _dig(audit, "scored_signals", default={})
    guardrails = _dig(audit, "guardrails_evals", default={})
    checks = guardrails.get("checks") if isinstance(guardrails.get("checks"), list) else []
    passed_checks = sum(1 for check in checks if isinstance(check, dict) and check.get("ok"))
    clusters = aggregates.get("category_urgency") if isinstance(aggregates.get("category_urgency"), list) else []
    history_categories = history.get("top_categories") if isinstance(history.get("top_categories"), list) else []
    controls_ok = guardrails.get("passed") is True and audit.get("within_budget") is True
    basis = str(aggregates.get("evidence_basis") or scored.get("evidence_basis") or "unknown")
    priorities = [_priority(row, controls_ok, basis) for row in clusters if isinstance(row, dict)]
    disposition = str(audit.get("disposition") or "PENDING_HUMAN_APPROVAL")
    return {
        "disposition": disposition,
        "basis": basis,
        "mode": str(audit.get("mode") or "unknown"),
        "historical_rows": _dig(audit, "ml_metrics", "historical_rows", default="n/a"),
        "incoming_rows": scored.get("incoming_rows", "n/a"),
        "high_urgency": aggregates.get("high_urgency_count", "n/a"),
        "evidence_rows": aggregates.get("evidence_rows", "n/a"),
        "low_confidence": scored.get("n_low_confidence", "n/a"),
        "category_accuracy": _fmt(category.get("accuracy")),
        "category_f1": _fmt(category.get("f1_weighted")),
        "urgency_accuracy": _fmt(urgency.get("accuracy")),
        "urgency_f1": _fmt(urgency.get("f1_weighted")),
        "urgency_f1_value": _as_float(urgency.get("f1_weighted")),
        "guardrail_passed": guardrails.get("passed") is True,
        "guardrail_score": _fmt(guardrails.get("score"), 2),
        "guardrail_checks": f"{passed_checks}/{len(checks)}" if checks else "n/a",
        "tokens": audit.get("estimated_tokens", "n/a"),
        "cost": _fmt(audit.get("estimated_cost_usd"), 6),
        "cap": _fmt(audit.get("budget_cap_usd"), 2),
        "within_budget": audit.get("within_budget") is True,
        "history_leader": _leader(history_categories),
        "new_leader": _leader(aggregates.get("top_categories") if isinstance(aggregates.get("top_categories"), list) else []),
        "priorities": priorities,
        "anomalies": aggregates.get("source_anomalies") if isinstance(aggregates.get("source_anomalies"), list) else [],
        "proposal_present": bool(proposal.strip()),
        "brief_present": bool(brief.strip()),
        "proposal_pending": "STATUS: PENDING_HUMAN_APPROVAL" in proposal,
        "audit_present": bool(audit),
    }


def _priority(row: dict[str, Any], controls_ok: bool, basis: str) -> dict[str, Any]:
    high_count = int(row.get("high_count") or 0)
    high_rate = float(row.get("high_rate") or 0)
    act_now = (
        controls_ok
        and basis == "ml_predictions_on_new_signals"
        and high_count >= ACT_NOW_MIN_HIGH
        and high_rate >= ACT_NOW_MIN_RATE
    )
    return {
        "category": str(row.get("category") or "unknown"),
        "count": row.get("count", "n/a"),
        "high_count": high_count,
        "high_rate": _fmt(high_rate, 1, scale=100),
        "action": "act_now" if act_now else "wait",
    }


def _render(view: dict[str, Any]) -> str:
    badge_class = "badge ok" if view["disposition"] == "PENDING_HUMAN_APPROVAL" else "badge stop"
    spend_width = _spend_width(view)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Machine-speed strategy — 60-second pitch</title>
<style>
:root {{
  --paper: #f3f0ea;
  --ink: #1c1917;
  --muted: #57534e;
  --line: #e6e1d8;
  --navy: #1e3a5f;
  --teal: #0f5f5a;
  --rust: #9a3412;
  --card: #fffcf8;
}}
* {{ box-sizing: border-box; }}
html, body {{ height: auto; }}
body {{
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 12.5px/1.35 "Segoe UI", "Helvetica Neue", sans-serif;
}}
.screen {{
  height: auto;
  max-width: 1280px;
  margin: 0 auto;
  padding: 16px 20px 8px;
  display: grid;
  grid-template-rows: auto auto auto auto auto auto;
  align-items: start;
  gap: 7px;
}}
header {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
.eyebrow {{
  margin: 0;
  color: var(--teal);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}}
h1 {{ margin: 1px 0 0; font-size: 22px; letter-spacing: -0.03em; line-height: 1; }}
.badge {{
  border-radius: 999px;
  padding: 4px 9px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.03em;
  white-space: nowrap;
}}
.badge.ok {{ background: #ffedd5; color: var(--rust); }}
.badge.stop {{ background: #fee2e2; color: #991b1b; }}
.thesis {{
  margin: 0;
  padding: 7px 10px;
  background: var(--navy);
  color: #f8fafc;
  border-radius: 10px;
}}
.strip, .metrics, .board {{ display: grid; gap: 7px; }}
.strip {{ grid-template-columns: repeat(5, 1fr); }}
.step, .metric, .panel {{
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 10px;
}}
.step {{ padding: 6px 8px; }}
.step b {{ display: block; color: var(--navy); font-size: 10px; letter-spacing: 0.05em; }}
.step strong {{ display: block; font-size: 12px; }}
.step span {{ display: block; color: var(--muted); font-size: 11px; }}
.metrics {{ grid-template-columns: 1.1fr 1.15fr 0.8fr 0.9fr 1fr; }}
.metric {{ padding: 6px 8px; border-top: 3px solid var(--navy); }}
.metric.warn {{ border-top-color: #c2410c; background: #fff7ed; }}
.metric.good {{ border-top-color: var(--teal); }}
.metric .k {{ color: var(--muted); font-size: 10px; text-transform: uppercase; letter-spacing: 0.04em; }}
.metric .v {{ font-size: 18px; font-weight: 700; letter-spacing: -0.03em; line-height: 1.1; }}
.metric p {{ margin: 2px 0 0; color: var(--muted); font-size: 11px; }}
.board {{
  grid-template-columns: 1.25fr 1fr 0.9fr 0.85fr;
  align-items: start;
  height: auto;
}}
.panel {{
  height: auto;
  align-self: start;
  padding: 8px 10px;
  border-top: 3px solid var(--line);
  overflow: hidden;
}}
.panel.signal {{ border-top-color: var(--teal); }}
.panel.trade {{ border-top-color: var(--rust); }}
.panel.gov {{ border-top-color: var(--navy); }}
.panel.human {{ border-top-color: #b45309; }}
h2 {{ margin: 0 0 2px; font-size: 13px; }}
.kicker {{ margin: 0 0 6px; color: var(--muted); font-size: 11px; }}
.bar {{ display: grid; grid-template-columns: 78px 1fr 52px; gap: 6px; align-items: center; margin: 3px 0; }}
.bar .name {{ font-weight: 650; text-transform: capitalize; }}
.track {{ height: 8px; background: #efeae2; border-radius: 99px; overflow: hidden; }}
.track i {{ display: block; height: 100%; background: #1d4e89; border-radius: 99px; position: relative; }}
.track i b {{
  display: block; height: 100%; background: #c2410c; border-radius: 99px 0 0 99px;
}}
.meta {{ color: var(--muted); font-size: 11px; text-align: right; }}
ul {{ margin: 0; padding-left: 16px; }}
li {{ margin: 3px 0; }}
.pill {{
  display: inline-block;
  margin: 0 4px 4px 0;
  border-radius: 999px;
  padding: 2px 7px;
  font-size: 11px;
  font-weight: 700;
}}
.pill.now {{ background: #ffedd5; color: var(--rust); }}
.pill.wait {{ background: #f5f5f4; color: #44403c; }}
.meter {{ height: 8px; background: #efeae2; border-radius: 99px; margin: 6px 0 2px; }}
.meter i {{ display: block; height: 100%; min-width: 4px; background: var(--teal); border-radius: 99px; width: {spend_width}%; }}
.sign {{ display: flex; gap: 4px; flex-wrap: wrap; margin-top: 4px; }}
.sign span {{
  border: 1px dashed #d6d3d1;
  border-radius: 999px;
  padding: 2px 7px;
  color: var(--muted);
  font-size: 11px;
}}
.script {{
  background: #142233;
  color: #f8fafc;
  border-radius: 10px;
  padding: 7px 10px;
}}
.toolbar {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
.script h2 {{ color: #f8fafc; margin: 0; font-size: 12px; }}
.script p {{ margin: 4px 0 0; font-size: 12.5px; line-height: 1.35; }}
button {{
  background: transparent;
  color: #e2e8f0;
  border: 1px solid #64748b;
  border-radius: 999px;
  padding: 2px 8px;
  font-size: 11px;
  cursor: pointer;
}}
.slides {{
  max-width: 1280px;
  margin: 0 auto;
  padding: 8px 20px 22px;
}}
.slides-head {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}}
.slides h2 {{ margin: 0; font-size: 16px; }}
.switch {{ display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }}
.switch button {{
  color: var(--ink);
  background: var(--card);
  border-color: #d6d3d1;
}}
.switch button[aria-current="true"] {{
  background: var(--navy);
  color: #fff;
  border-color: var(--navy);
}}
.deck {{
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}}
.slide {{
  background: var(--card);
  border: 1px solid var(--line);
  border-top: 3px solid var(--navy);
  border-radius: 10px;
  padding: 10px 12px 12px;
  opacity: 0.72;
}}
.slide.active {{
  opacity: 1;
  border-color: var(--navy);
  box-shadow: 0 8px 18px rgba(30, 58, 95, 0.08);
}}
.slide .num {{
  color: var(--teal);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
}}
.slide h3 {{ margin: 2px 0 6px; font-size: 14px; letter-spacing: -0.02em; }}
.slide li {{ font-size: 12.5px; }}
footer {{ color: var(--muted); font-size: 10px; padding: 0 20px 16px; max-width: 1280px; margin: 0 auto; }}
@media (max-width: 1100px), (max-height: 680px) {{
  .screen {{ height: auto; display: block; }}
  .strip, .metrics, .board, .script {{ margin-top: 7px; }}
}}
@media (max-width: 900px) {{
  .strip, .metrics, .board, .deck {{ grid-template-columns: 1fr; }}
}}
</style>
</head>
<body>
<section class="screen">
  <header>
    <div>
      <p class="eyebrow">Inspired by Leading at machine speed · RELEX</p>
      <h1>Machine-speed strategy</h1>
    </div>
    <div class="{badge_class}">{_e(view["disposition"])}</div>
  </header>
  <p class="thesis">{_e(_thesis(view))}</p>
  <section class="strip" aria-label="End-to-end process">{_steps()}</section>
  <section class="metrics" aria-label="Key metrics">{_metrics(view)}</section>
  <section class="board">
    <article class="panel signal">
      <h2>Signal and ML</h2>
      <p class="kicker">{_e(_shift_sentence(view))}</p>
      {_bars(view["priorities"])}
    </article>
    <article class="panel trade">
      <h2>Business trade-offs</h2>
      <p class="kicker">Value is a faster cycle without an unvetted strategy change.</p>
      <ul>
        <li><b>Speed vs risk.</b> Review access and activation now. Do not spend the same week rushing the roadmap.</li>
        <li><b>Cost vs coverage.</b> Staff the predicted clusters only. No new source cleared the anomaly rule, so skip a blanket queue program.</li>
        <li><b>Model vs action.</b> Category F1 {_e(view["category_f1"])} chooses the queue. Urgency F1 {_e(view["urgency_f1"])} is a triage cue, not severity.</li>
      </ul>
    </article>
    <article class="panel gov">
      <h2>Governance and cost</h2>
      <p class="kicker">Same-run draft, hard stop on drift, spend capped.</p>
      <ul>
        <li>Guardrails {_e(view["guardrail_score"])} · {"PASS" if view["guardrail_passed"] else "FAIL"} · {_e(view["guardrail_checks"])}.</li>
        <li>Least privilege: read strategy and aggregates only. No production write. No self-approval.</li>
        <li>FinOps {_e(view["tokens"])} tokens · ${ _e(view["cost"]) } of ${ _e(view["cap"]) } cap.</li>
      </ul>
      <div class="meter" title="Share of the budget cap"><i></i></div>
      <p class="kicker">Spend stays inside the cap. A failed check blocks the draft before sign-off.</p>
    </article>
    <article class="panel human">
      <h2>Human decision</h2>
      <p class="kicker">The owner signs. The agent does not.</p>
      {_pills(view["priorities"])}
      <div class="sign">
        <span>Accept</span><span>Accept with edits</span><span>Reject</span>
      </div>
      <p class="kicker">Name and date stay blank until a person writes them. Status remains pending.</p>
    </article>
  </section>
  <section class="script">
    <div class="toolbar">
      <h2>60-second pitch</h2>
      <button type="button" id="lang-toggle" aria-pressed="false">Show Finnish</button>
    </div>
    <p id="pitch-en">{_e(_script_en(view))}</p>
    <p id="pitch-fi" hidden>{_e(_script_fi(view))}</p>
  </section>
</section>
{_slides(view)}
<footer>
    Live figures from audit_log.json ({"loaded" if view["audit_present"] else "missing"}),
    proposed_strategy.md ({"pending marker found" if view["proposal_pending"] else "missing or unmarked"}),
    executive_brief.md ({"loaded" if view["brief_present"] else "missing"}).
    Open this file in a browser. No server required.
</footer>
<script>
const button = document.getElementById("lang-toggle");
const finnish = document.getElementById("pitch-fi");
const english = document.getElementById("pitch-en");
button.addEventListener("click", () => {{
  const showFinnish = finnish.hidden;
  finnish.hidden = !showFinnish;
  english.hidden = showFinnish;
  button.textContent = showFinnish ? "Show English" : "Show Finnish";
  button.setAttribute("aria-pressed", showFinnish ? "true" : "false");
}});
const cards = Array.from(document.querySelectorAll(".slide"));
const dots = Array.from(document.querySelectorAll("[data-slide]"));
const label = document.getElementById("slide-label");
function showSlide(next) {{
  const index = (next + cards.length) % cards.length;
  cards.forEach((card, i) => card.classList.toggle("active", i === index));
  dots.forEach((dot, i) => dot.setAttribute("aria-current", i === index ? "true" : "false"));
  if (label) label.textContent = dots[index].dataset.label || dots[index].textContent;
}}
document.getElementById("slide-prev").addEventListener("click", () => {{
  const current = cards.findIndex((card) => card.classList.contains("active"));
  showSlide(current - 1);
}});
document.getElementById("slide-next").addEventListener("click", () => {{
  const current = cards.findIndex((card) => card.classList.contains("active"));
  showSlide(current + 1);
}});
dots.forEach((dot) => dot.addEventListener("click", () => showSlide(Number(dot.dataset.slide))));
</script>
</body>
</html>
"""


def _slides(view: dict[str, Any]) -> str:
    act = ", ".join(row["category"] for row in view["priorities"] if row["action"] == "act_now") or "no cluster"
    wait = ", ".join(row["category"] for row in view["priorities"] if row["action"] == "wait") or "the remaining goals"
    slides = [
        (
            "Business Value & Speed",
            "Business Value & Speed",
            [
                f"Shorten the path from live customer and operational signals to leadership review. {view['incoming_rows']} new signals are scored in the same run as the draft, so the response does not wait for the next deck cycle.",
                f"Prevent unvetted strategy drift. The agent proposes and cannot approve. Disposition stays {view['disposition']} until an owner signs.",
                f"Cap spend with FinOps. This run is {view['tokens']} estimated tokens and ${view['cost']}, inside a ${view['cap']} cap.",
                "Keep ownership human. The sign-off line stays blank until a named person writes it.",
            ],
        ),
        (
            "ML Triage & Governed Agent",
            "ML Triage & Governed Agent",
            [
                f"ML ranks and aggregates the incoming batch. Trained on {view['historical_rows']} labeled signals, category F1 {view['category_f1']} points the queue from {view['history_leader']} to {view['new_leader']}.",
                f"Weak urgency stays a review-queue cue, not ground truth. Urgency F1 is {view['urgency_f1']}. {view['high_urgency']} of {view['evidence_rows']} rows are flagged so a person knows what to read first.",
                f"A narrowly scoped agent drafts one proposal from those aggregates. Guardrails score {view['guardrail_score']} ({view['guardrail_checks']}), the audit log records the run, and approval stays human.",
            ],
        ),
        (
            "Action Queue vs. Hold",
            "Action Queue vs. Hold",
            [
                f"Queue for human review now: {act}. Those predicted clusters cleared the bar.",
                f"Hold {wait}. Do not accelerate the roadmap, do not expand into unverified channels, and do not rewrite published goals. No new source cleared the anomaly rule.",
                f"Disposition stays {view['disposition']} until a person accepts, edits, or rejects the draft.",
            ],
        ),
    ]
    cards = []
    tabs = []
    for index, (label, title, bullets) in enumerate(slides):
        items = "".join(f"<li>{_e(bullet)}</li>" for bullet in bullets)
        active = " active" if index == 0 else ""
        current = "true" if index == 0 else "false"
        cards.append(
            f'<article class="slide{active}" id="slide-{index + 1}">'
            f'<h3>{_e(title)}</h3><ul>{items}</ul></article>'
        )
        tabs.append(
            f'<button type="button" data-slide="{index}" data-label="{_e(label)}" aria-current="{current}">{_e(label)}</button>'
        )
    return (
        '<section class="slides" aria-label="Business slides">'
        '<div class="slides-head"><h2>Business slides</h2>'
        '<div class="switch">'
        '<button type="button" id="slide-prev">Prev</button>'
        + "".join(tabs)
        + '<button type="button" id="slide-next">Next</button>'
        f'<span id="slide-label">{_e(slides[0][0])}</span>'
        "</div></div>"
        f'<div class="deck">{"".join(cards)}</div></section>'
    )


def _thesis(view: dict[str, Any]) -> str:
    return (
        "Move from the next slide cycle to a same-run draft: ML ranks new signals, a narrow agent proposes, "
        "guardrails and a spend cap block unvetted drift, and a person still signs before strategy changes."
    )


def _steps() -> str:
    steps = [
        ("01", "Incoming signals", "Unlabeled notes from support, Slack, meetings, and metrics."),
        ("02", "ML detection", "History trains the baseline. The new batch is scored and aggregated."),
        ("03", "Scoped agent", "One draft. It cites predicted clusters and cannot approve itself."),
        ("04", "Guardrails and FinOps", "Safety, least privilege, human approval, audit, and the budget cap."),
        ("05", "Human sign-off", "The decision and the audit trail. Nothing is applied before that."),
    ]
    return "".join(
        f'<article class="step"><b>{_e(number)}</b><strong>{_e(title)}</strong><span>{_e(detail)}</span></article>'
        for number, title, detail in steps
    )


def _metrics(view: dict[str, Any]) -> str:
    caveat = (
        f"F1 {view['urgency_f1']} is a triage cue, not ground truth."
        if view["urgency_f1_value"] is None or view["urgency_f1_value"] < 0.5
        else f"Weighted F1 {view['urgency_f1']}."
    )
    cards = [
        ("Category F1", view["category_f1"], f"Holdout accuracy {view['category_accuracy']}. Points the queue.", " good"),
        ("Urgency F1", view["urgency_f1"], caveat, " warn"),
        ("New signals", view["incoming_rows"], f"{view['high_urgency']} of {view['evidence_rows']} predicted high urgency.", ""),
        ("Guardrails", view["guardrail_score"], f"{'PASS' if view['guardrail_passed'] else 'FAIL'} · {view['guardrail_checks']} checks. Stops drift.", " good" if view["guardrail_passed"] else " warn"),
        ("FinOps", f"${view['cost']}", f"{view['tokens']} tokens · cap ${view['cap']} · {'inside' if view['within_budget'] else 'over'}.", " good" if view["within_budget"] else " warn"),
    ]
    return "".join(
        f'<article class="metric{tone}"><div class="k">{_e(label)}</div><div class="v">{_e(value)}</div><p>{_e(note)}</p></article>'
        for label, value, note, tone in cards
    )


def _bars(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "<p class='kicker'>No category aggregates were in the audit log.</p>"
    counts = [int(row["count"]) for row in rows if str(row["count"]).isdigit() or isinstance(row["count"], int)]
    max_count = max(counts, default=1) or 1
    parts = []
    for row in rows:
        count = int(row["count"]) if isinstance(row["count"], int) or str(row["count"]).isdigit() else 0
        high = int(row["high_count"])
        volume = round(100 * count / max_count)
        hot = 0 if count == 0 else round(100 * high / count)
        parts.append(
            "<div class='bar'>"
            f"<span class='name'>{_e(row['category'])}</span>"
            f"<span class='track'><i style='width:{volume}%'><b style='width:{hot}%'></b></i></span>"
            f"<span class='meta'>{_e(high)}/{_e(count)}</span>"
            "</div>"
        )
    return "".join(parts)


def _pills(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "<p class='kicker'>No priorities to sign.</p>"
    return "".join(
        f"<span class='pill {'now' if row['action'] == 'act_now' else 'wait'}'>"
        f"{'Review' if row['action'] == 'act_now' else 'Hold'} {_e(row['category'])} {_e(row['high_count'])}/{_e(row['count'])}"
        "</span>"
        for row in rows
    )


def _spend_width(view: dict[str, Any]) -> int:
    cost = _as_float(view.get("cost"))
    cap = _as_float(view.get("cap"))
    if cost is None or cap is None or cap <= 0:
        return 4
    return max(4, min(100, round(100 * cost / cap)))


def _tags(rows: list[dict[str, Any]], kind: str, label: str) -> str:
    if not rows:
        return f'<span class="tag {kind}">{_e(label)}: none</span>'
    names = ", ".join(f"{row['category']} {row['high_count']}/{row['count']}" for row in rows)
    return f'<span class="tag {kind}">{_e(label)}: {_e(names)}</span>'


def _priority_list(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "<p>No category aggregates were in the audit log.</p>"
    items = "".join(
        f"<li>{_e(row['category'])}: {_e(row['high_count'])} high-urgency of {_e(row['count'])} ({_e(row['high_rate'])}%). "
        f"{'Human review this week.' if row['action'] == 'act_now' else 'Do not move the published goal.'}</li>"
        for row in rows
    )
    return f"<ul>{items}</ul>"


def _shift_sentence(view: dict[str, Any]) -> str:
    if not view["audit_present"]:
        return "The audit log was missing, so this pitch has no live counts."
    return (
        f"Labeled history was led by {view['history_leader']}. "
        f"The new ML-predicted batch is led by {view['new_leader']}. "
        f"Basis: {view['basis']}. Mode: {view['mode']}."
    )


def _script_fi(view: dict[str, Any]) -> str:
    act = ", ".join(row["category"] for row in view["priorities"] if row["action"] == "act_now") or "ei yhtään klusteria"
    wait = ", ".join(row["category"] for row in view["priorities"] if row["action"] == "wait") or "muut tavoitteet"
    return (
        f"Minuutissa: strategia ei odota seuraavaa esitystä. Se elää tiedostossa. "
        f"Koulutamme {view['historical_rows']} merkityllä signaalilla ja pisteytämme {view['incoming_rows']} uutta merkitsemätöntä samassa ajossa. "
        f"Kategorian holdout-F1 on {view['category_f1']}: riittävä ohjaamaan jonoa. "
        f"Kiireellisyyden F1 on {view['urgency_f1']}, joten korkea pistemäärä on jonon vihje, ei totuus. "
        f"Johto siirtyy kohteesta {view['history_leader']} kohteeseen {view['new_leader']}; "
        f"{view['high_urgency']}/{view['evidence_rows']} on ennustettu kiireelliseksi. "
        f"Käsittele tällä viikolla: {act}. Pidä tauolla: {wait}, myös roadmapin kiirehtiminen. "
        f"Guardrails {view['guardrail_score']} ({view['guardrail_checks']}). "
        f"Arvioitu kulu ${view['cost']} katosta ${view['cap']}. "
        f"Luonnos pysyy tilassa {view['disposition']}: nopeampi vaste, ei tarkastamatonta ajautumista, kulukatto, ja omistaja päättää."
    )


def _script_en(view: dict[str, Any]) -> str:
    act = ", ".join(row["category"] for row in view["priorities"] if row["action"] == "act_now") or "no cluster"
    wait = ", ".join(row["category"] for row in view["priorities"] if row["action"] == "wait") or "the other goals"
    return (
        f"In one minute: strategy no longer waits on the next deck. It lives in a file. "
        f"We train on {view['historical_rows']} labeled signals, then score {view['incoming_rows']} new unlabeled ones in the same run. "
        f"Category holdout F1 is {view['category_f1']}, enough to point the queue. "
        f"Urgency F1 is {view['urgency_f1']}, so a high score is a triage cue, not ground truth. "
        f"The lead moves from {view['history_leader']} to {view['new_leader']}, with {view['high_urgency']} of {view['evidence_rows']} predicted high urgency. "
        f"Review {act} this week. Hold {wait}, including any roadmap rush. "
        f"Guardrails score {view['guardrail_score']} ({view['guardrail_checks']}). "
        f"Estimated spend is ${view['cost']} against a ${view['cap']} cap. "
        f"The draft stays {view['disposition']}: faster response, no unvetted drift, spend capped, and the owner still decides."
    )


def _leader(rows: list[dict[str, Any]]) -> str:
    if not rows or not isinstance(rows[0], dict):
        return "n/a"
    name = rows[0].get("category", "n/a")
    count = rows[0].get("count", "n/a")
    return f"{name} ({count})"


def _read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _dig(payload: dict[str, Any], *keys: str, default: Any = None) -> Any:
    current: Any = payload
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fmt(value: Any, digits: int = 4, scale: float = 1) -> str:
    number = _as_float(value)
    if number is None:
        return "n/a"
    return f"{number * scale:.{digits}f}"


def _e(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)
