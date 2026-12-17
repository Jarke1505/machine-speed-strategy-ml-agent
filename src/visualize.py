"""Executive charts for one strategy run.

Prefers matplotlib. If it is missing or fails, draws a simpler PNG with PIL
when that is installed. The pipeline still finishes if neither can draw.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.executive_brief import build_priorities

LOOP_STEPS = (
    "Incoming signals",
    "ML detection and prioritization",
    "Scoped agent proposal",
    "Guardrails, budget, and trust",
    "Human decision\nPENDING_HUMAN_APPROVAL",
    "Audit log",
)


def render_executive_visuals(
    summary: dict[str, Any],
    output_dir: Path,
    *,
    controls_pass: bool,
    within_budget: bool,
) -> dict[str, Any]:
    """Write the two management charts and report which renderer succeeded."""
    output_dir.mkdir(parents=True, exist_ok=True)
    loop_path = output_dir / "decision_loop.png"
    signals_path = output_dir / "executive_signals.png"
    priorities = build_priorities(summary, controls_pass, within_budget)
    errors: list[str] = []
    for renderer in (_render_matplotlib, _render_pil):
        try:
            renderer(loop_path, signals_path, summary, priorities)
        except Exception as exc:
            errors.append(f"{renderer.__name__}: {exc.__class__.__name__}")
            continue
        return {
            "renderer": "matplotlib" if renderer is _render_matplotlib else "pil_fallback",
            "decision_loop": "outputs/decision_loop.png",
            "executive_signals": "outputs/executive_signals.png",
            "notes": "Charts written.",
            "errors": errors,
        }
    return {
        "renderer": "unavailable",
        "decision_loop": None,
        "executive_signals": None,
        "notes": "No chart renderer succeeded. The brief and audit log are still written.",
        "errors": errors,
    }


def _render_matplotlib(
    loop_path: Path,
    signals_path: Path,
    summary: dict[str, Any],
    priorities: list[dict[str, Any]],
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

    _draw_loop(plt, FancyBboxPatch, FancyArrowPatch, loop_path)
    _draw_signals(plt, signals_path, summary, priorities)
    plt.close("all")


def _draw_loop(plt: Any, fancy_box: Any, fancy_arrow: Any, path: Path) -> None:
    figure, axis = plt.subplots(figsize=(12.2, 5.4), dpi=140)
    axis.set_xlim(0, 12)
    axis.set_ylim(0, 6)
    axis.axis("off")
    figure.patch.set_facecolor("#F7F5F2")
    axis.set_facecolor("#F7F5F2")
    axis.set_title("Decision loop: signals to a human decision", loc="left", fontsize=15, color="#1F2933", pad=8)

    positions = [(0.4, 3.3), (4.2, 3.3), (8.0, 3.3), (8.0, 0.7), (4.2, 0.7), (0.4, 0.7)]
    for (x, y), label in zip(positions, LOOP_STEPS, strict=True):
        box = fancy_box(
            (x, y),
            3.4,
            1.35,
            boxstyle="round,pad=0.04,rounding_size=0.12",
            linewidth=1.2,
            edgecolor="#1D4E89",
            facecolor="#FFFFFF",
        )
        axis.add_patch(box)
        axis.text(x + 1.7, y + 0.67, label, ha="center", va="center", fontsize=10, color="#1F2933")

    arrows = [((3.8, 3.97), (4.2, 3.97)), ((7.6, 3.97), (8.0, 3.97)), ((9.7, 3.3), (9.7, 2.05)), ((8.0, 1.37), (7.6, 1.37)), ((4.2, 1.37), (3.8, 1.37))]
    for start, end in arrows:
        axis.add_patch(
            fancy_arrow(
                start,
                end,
                arrowstyle="-|>",
                mutation_scale=14,
                linewidth=1.6,
                color="#0F6E6E",
            )
        )
    axis.annotate(
        "",
        xy=(2.1, 3.3),
        xytext=(2.1, 2.05),
        arrowprops={"arrowstyle": "->", "color": "#9A3412", "lw": 1.4},
    )
    axis.text(2.28, 2.45, "next batch\n(no auto-apply)", fontsize=8, color="#9A3412")
    axis.text(
        0.4,
        5.55,
        "The human decision is the gate. The audit log records the run; it does not approve the draft.",
        fontsize=9,
        color="#52606D",
    )
    figure.tight_layout()
    figure.savefig(path, dpi=140)
    plt.close(figure)


def _draw_signals(plt: Any, path: Path, summary: dict[str, Any], priorities: list[dict[str, Any]]) -> None:
    categories = [row["category"] for row in summary["aggregates"]["top_categories"]]
    if not categories:
        categories = ["none"]
        volumes = [0]
        highs = [0]
    else:
        volumes = [int(row["count"]) for row in summary["aggregates"]["top_categories"]]
        high_by_category = {row["category"]: int(row["high_count"]) for row in summary["aggregates"]["category_urgency"]}
        highs = [high_by_category.get(name, 0) for name in categories]

    figure, axes = plt.subplots(1, 2, figsize=(12.2, 5.2), dpi=140)
    figure.patch.set_facecolor("#F7F5F2")
    indexes = list(range(len(categories)))
    width = 0.38
    axes[0].bar([index - width / 2 for index in indexes], volumes, width=width, color="#1D4E89", label="Volume")
    axes[0].bar([index + width / 2 for index in indexes], highs, width=width, color="#C2410C", label="High urgency")
    axes[0].set_xticks(indexes, categories, rotation=20, ha="right")
    axes[0].set_ylabel("Signals")
    axes[0].set_title("New batch: ML-predicted volume and urgency")
    axes[0].legend(frameon=False)
    axes[0].set_facecolor("#FFFFFF")
    for spine in ("top", "right"):
        axes[0].spines[spine].set_visible(False)

    labels = [row["category"] for row in priorities] or ["none"]
    scores = [row["high_count"] for row in priorities] or [0]
    colors = ["#9A3412" if row["action"] == "act_now" else "#94A3B8" for row in priorities] or ["#94A3B8"]
    axes[1].barh(labels[::-1], scores[::-1], color=colors[::-1])
    axes[1].set_xlabel("Predicted high-urgency count")
    axes[1].set_title("Draft attention versus urgency")
    axes[1].set_facecolor("#FFFFFF")
    for spine in ("top", "right"):
        axes[1].spines[spine].set_visible(False)
    axes[1].text(
        0.0,
        -0.18,
        "Rust = act now (human review). Gray = wait. Nothing here is approved.",
        transform=axes[1].transAxes,
        fontsize=8,
        color="#52606D",
    )
    figure.suptitle(
        f"Evidence: {summary['evidence_basis']}  |  {summary['evidence_rows']} rows in the decision set",
        fontsize=10,
        color="#52606D",
    )
    figure.tight_layout()
    figure.savefig(path, dpi=140)
    plt.close(figure)


def _render_pil(
    loop_path: Path,
    signals_path: Path,
    summary: dict[str, Any],
    priorities: list[dict[str, Any]],
) -> None:
    from PIL import Image, ImageDraw

    _pil_loop(Image, ImageDraw, loop_path)
    _pil_signals(Image, ImageDraw, signals_path, summary, priorities)


def _pil_loop(image_cls: Any, draw_cls: Any, path: Path) -> None:
    image = image_cls.new("RGB", (1400, 620), "#F7F5F2")
    draw = draw_cls.Draw(image)
    draw.text((40, 24), "Decision loop: signals to a human decision", fill="#1F2933")
    labels = [
        (40, 160, "1  Incoming signals"),
        (480, 160, "2  ML detection and priority"),
        (920, 160, "3  Scoped agent proposal"),
        (920, 380, "4  Guardrails, budget, trust"),
        (480, 380, "5  Human decision PENDING"),
        (40, 380, "6  Audit log"),
    ]
    for x, y, label in labels:
        draw.rounded_rectangle((x, y, x + 400, y + 110), radius=12, outline="#1D4E89", width=3, fill="#FFFFFF")
        draw.text((x + 24, y + 42), label, fill="#1F2933")
    draw.text((40, 530), "Human decision is the gate. Next batch returns through the audit log. No auto-apply.", fill="#52606D")
    image.save(path, format="PNG")


def _pil_signals(
    image_cls: Any,
    draw_cls: Any,
    path: Path,
    summary: dict[str, Any],
    priorities: list[dict[str, Any]],
) -> None:
    image = image_cls.new("RGB", (1400, 640), "#F7F5F2")
    draw = draw_cls.Draw(image)
    draw.text((40, 24), "New batch: ML-predicted volume and urgency", fill="#1F2933")
    max_count = max((int(row["count"]) for row in summary["aggregates"]["top_categories"]), default=1) or 1
    for index, row in enumerate(summary["aggregates"]["top_categories"]):
        y = 80 + index * 70
        volume_width = int(360 * row["count"] / max_count)
        high_width = int(360 * row["high_count"] / max_count)
        draw.text((40, y), str(row["category"]), fill="#1F2933")
        draw.rectangle((220, y, 220 + volume_width, y + 18), fill="#1D4E89")
        draw.rectangle((220, y + 26, 220 + high_width, y + 44), fill="#C2410C")
        draw.text((600, y), f"{row['count']} vol / {row['high_count']} high", fill="#52606D")
    draw.text((760, 24), "Draft attention versus urgency", fill="#1F2933")
    max_high = max((int(row["high_count"]) for row in priorities), default=1) or 1
    for index, row in enumerate(priorities):
        y = 80 + index * 70
        width = int(400 * row["high_count"] / max_high)
        color = "#9A3412" if row["action"] == "act_now" else "#94A3B8"
        draw.text((760, y), f"{row['category']} ({row['action']})", fill="#1F2933")
        draw.rectangle((760, y + 28, 760 + width, y + 48), fill=color)
    draw.text((40, 580), "Blue = volume. Rust = high urgency or act-now review. Gray = wait. Not approved.", fill="#52606D")
    image.save(path, format="PNG")
