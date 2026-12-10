"""
tools/draw_architecture.py
--------------------------
Draws docs/screenshots/architecture.png, the system diagram used in the report.
Usage:  python tools/draw_architecture.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots" / "architecture.png"
INK, MUTED = "#1f2933", "#52606d"
FILL = {"data": "#e8f1fb", "engine": "#fdf3e1", "agent": "#e9f6ee", "auto": "#f3ecfb"}


def box(ax, x, y, w, h, title, lines, kind):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=FILL[kind], ec=INK, lw=1))
    ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="top", fontsize=10.5, weight="bold", color=INK)
    ax.text(x + w / 2, y + h - 0.55, "\n".join(lines), ha="center", va="top", fontsize=8.3, color=MUTED,
            linespacing=1.35)


def arrow(ax, x1, y1, x2, y2, label="", dy=0.14):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1))
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, label, fontsize=7.8, color=MUTED, ha="center", va="bottom")


def main() -> None:
    fig, ax = plt.subplots(figsize=(12, 7.2))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 7.4)
    ax.axis("off")
    box(ax, 0.2, 5.1, 2.6, 1.8, "Sensor data", ["NASA C-MAPSS FD002 / FD001", "(1 reading per flight)",
                                                 "CWRU bearings", "(48,000 readings per second)"], "data")
    box(ax, 0.2, 2.4, 2.6, 2.3, "Modelling engine", ["scikit-learn + pandas", "state = round(altitude)",
                                                    "z-scores per state, health index", "Random Forest RUL",
                                                    "(KNIME version: build guide)"], "engine")
    box(ax, 0.2, 0.3, 2.6, 1.7, "Python tools", ["k-Means + silhouette", "periodicity score",
                                                  "SciPy FFT features", "KNIME parity checker"], "engine")
    agents = [("1 Sensor Profiler", ["states, periodicity", "01_sensor_profiler.md"]),
              ("2 Method Selector", ["z-score or FFT", "Jev noul + binding rule", "02_method_selector.md"]),
              ("3 Prognostics Analyst", ["health state, RUL", "03_prognostics_analyst.md"]),
              ("4 Maintenance Planner", ["Jev choice per unit", "safety guard + LLM review",
                                         "04_maintenance_planner.md"])]
    for i, (t, l) in enumerate(agents):
        box(ax, 3.7, 5.55 - i * 1.6, 3.3, 1.35, t, l, "agent")
        if i:
            arrow(ax, 5.35, 5.55 - (i - 1) * 1.6, 5.35, 5.55 - i * 1.6 + 1.35)
    ax.text(5.35, 7.25, "crewAI agents  ->  runs/YYYY-MM-DD_HH-MM-SS/", ha="center", fontsize=9, color=INK, weight="bold")
    box(ax, 7.9, 4.9, 3.9, 2.0, "Ollama (local)", ["tev1: Jev-style decisions", "POST /v1/systemone",
                                                     "qwen2.5:3b: crewAI reasoning"], "auto")
    box(ax, 7.9, 0.3, 3.9, 2.4, "n8n", ["Schedule / Run now -> POST /run (api.py)",
                                        "Webhook <- Planner work orders",
                                        "-> work-order file (maintenance/)", "-> Telegram alert (optional)",
                                        "-> reply recorded in 04 md"], "auto")
    arrow(ax, 2.8, 6.2, 3.7, 6.2)
    arrow(ax, 2.8, 3.25, 3.7, 3.25)
    ax.text(3.0, 3.4, "CSV", fontsize=7.8, color=MUTED, ha="center")
    # Python tools serve every agent: a bracket along the agent column
    ax.plot([3.45, 3.45], [1.0, 6.6], color=MUTED, lw=1, ls=":")
    arrow(ax, 2.8, 1.15, 3.45, 1.15)
    ax.text(3.12, 0.15, "tools used by all agents", fontsize=7.8, color=MUTED, ha="center")
    arrow(ax, 7.0, 5.2, 7.9, 5.2)
    ax.text(7.45, 5.3, "decisions\n(Selector,\nPlanner)", fontsize=7.2, color=MUTED, ha="center", va="bottom")
    arrow(ax, 7.0, 1.3, 7.9, 1.3, "work orders", dy=0.08)
    # n8n starts each run: route along the right edge and the top, around the Ollama box
    ax.plot([11.8, 11.95, 11.95, 7.15], [1.5, 1.5, 7.08, 7.08], color=INK, lw=1)
    arrow(ax, 7.15, 7.08, 7.15, 6.95)
    ax.text(9.9, 7.12, "n8n starts each run (POST /run)", fontsize=7.8, color=MUTED, ha="center", va="bottom")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=150, bbox_inches="tight")
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
