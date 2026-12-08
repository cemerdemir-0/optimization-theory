"""Graphical abstract: problem -> model and methods -> main results, in one landscape figure.

Left: the example plan (same group, clear weather vs. evening rain) on the Antalya map.
Middle: the model and the methods in short text blocks.
Right: MILP vs. SA runtime over the number of venues (E1) and three headline numbers (E3, E4).
All numbers are read from results/*.csv, so the figure follows the experiments.

Usage:  python -m experiments.graphical_abstract
Outputs: figures/graphical_abstract.pdf, figures/graphical_abstract.png
"""

from __future__ import annotations

import pandas as pd

from experiments.common import FIGURES, RESULTS, make_instance
from src.instance import discretize
from src.model_milp import solve_milp
from src.plotting import plot_route

INK, MUTED, RULE = "#1a202c", "#4a5568", "#cbd5e0"
MILP_COLOR, SA_COLOR = "#2b6cb0", "#2f855a"  # same as in the E1/E2 figures
PANEL_BG = "#f7fafc"


def headline_numbers() -> dict[str, float]:
    e3 = pd.read_csv(RESULTS / "e3_summary.csv")
    e4 = pd.read_csv(RESULTS / "e4_summary.csv")
    pof = e3[e3.group_type == "conflicting"].price_of_fairness_pct.mean()
    storm = e4[(e4.traffic == "none") & (e4.weather == "storm")].loss_pct.iloc[0]
    rush = e4[(e4.traffic == "rush_hour") & (e4.weather == "clear")].clear_plan_still_feasible.iloc[0]
    return dict(pof=pof, storm=storm, naive_infeasible=100 * (1 - rush))


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(13, 5.2))
    fig.patch.set_facecolor("white")
    gs = fig.add_gridspec(2, 3, width_ratios=[1.25, 0.95, 1.1], height_ratios=[1, 1],
                          left=0.03, right=0.985, top=0.80, bottom=0.08, wspace=0.18, hspace=0.45)
    fig.text(0.5, 0.94, "Context-aware group evening planning: time-indexed MILP vs. simulated annealing on real Antalya data",
             ha="center", fontsize=13, fontweight="bold", color=INK)
    for x, title in ((0.03, "1  Problem"), (0.385, "2  Model and methods"), (0.655, "3  Results")):
        fig.text(x, 0.865, title, fontsize=11.5, fontweight="bold", color=MILP_COLOR)

    # ---- 1: example plans
    for row, weather in enumerate(("clear", "evening_rain")):
        ax = fig.add_subplot(gs[row, 0])
        inst = make_instance(30, 4, weather=weather, seed=0)
        D = discretize(inst)
        res = solve_milp(D, S=3)
        plot_route(inst, D, res.itinerary, ax=ax)
        ax.get_legend().remove()
        # the schedule goes into the title instead of labels next to the stops (they overlap at this size)
        for t in list(ax.texts):
            if t.get_text() and not t.get_text().isdigit():
                t.remove()
        stops = " → ".join(f"{inst.venues[v].category} {D.slot_clock(t)}" for v, t in res.itinerary)
        head = "clear evening" if weather == "clear" else "rain 20:00-22:00: park moved before the rain"
        ax.set_title(f"{head}\n{stops}", fontsize=9, color=INK)
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.tick_params(labelbottom=False, labelleft=False, length=0)

    # ---- 2: model and methods
    ax = fig.add_subplot(gs[:, 1])
    ax.axis("off")
    blocks = [
        ("Decide", "up to S venues, their order and start times\nfor a group of friends (18:00-24:00)"),
        ("Objective", "λ · mean utility + (1-λ) · least happy member\nutility = preference - travel - idle time"),
        ("Constraints", "opening hours · hourly weather (outdoor)\ntime-dependent traffic · budget per person"),
        ("Class", "time-indexed MILP, NP-hard\n(orienteering problem with time windows)"),
        ("Methods", "branch and bound (flow formulation)\nLP relaxation: bounds + shadow prices\nsimulated annealing · greedy baseline"),
        ("Data", "861 OpenStreetMap venues\nDijkstra on the Antalya road network"),
    ]
    y = 0.98
    for head, body in blocks:
        ax.text(0.0, y, head, fontsize=9.5, fontweight="bold", color=INK, va="top", transform=ax.transAxes)
        ax.text(0.0, y - 0.045, body, fontsize=8.6, color=MUTED, va="top", linespacing=1.35, transform=ax.transAxes)
        y -= 0.06 + 0.045 * (body.count("\n") + 1)

    # ---- 3a: runtime over venues (E1)
    e1 = pd.read_csv(RESULTS / "e1_scalability.csv")
    v = e1[e1.sweep == "venues"]
    ax = fig.add_subplot(gs[0, 2])
    for method, color, label in (("milp", MILP_COLOR, "MILP (branch and bound)"), ("sa", SA_COLOR, "simulated annealing")):
        g = v[v.method == method].groupby("n_venues").runtime_s.mean()
        ax.plot(g.index, g.values, marker="o", ms=5, lw=2, color=color, label=label)
    ax.axhline(300, ls=":", lw=1, color=MUTED)
    ax.text(10, 330, "300 s time limit", fontsize=7.5, color=MUTED)
    ax.set_yscale("log")
    ax.set_xlabel("candidate venues", fontsize=8.5, color=MUTED)
    ax.set_ylabel("runtime [s]", fontsize=8.5, color=MUTED)
    ax.tick_params(labelsize=8, colors=MUTED)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7.5, frameon=False, loc="center right")
    ax.set_title("MILP exact up to ~100 venues; beyond, SA is as good or better", fontsize=8.5, color=INK)

    # ---- 3b: headline numbers
    n = headline_numbers()
    ax = fig.add_subplot(gs[1, 2])
    ax.axis("off")
    tiles = [(f"{n['pof']:.1f} %", "of mean utility lost\nto protect the least\nhappy member\n(conflicting groups)"),
             (f"{n['storm']:.0f} %", "utility lost in a\nstorm (no outdoor\nvenues possible)"),
             (f"{n['naive_infeasible']:.0f} %", "of plans made for\nempty roads fail\nat rush hour")]
    for i, (value, label) in enumerate(tiles):
        x = i / 3 + 0.005
        ax.add_patch(plt.Rectangle((x, 0.02), 0.31, 0.92, transform=ax.transAxes, fc=PANEL_BG, ec=RULE, lw=0.8))
        ax.text(x + 0.155, 0.70, value, ha="center", va="center", fontsize=20, fontweight="bold", color=INK,
                transform=ax.transAxes)
        ax.text(x + 0.155, 0.28, label, ha="center", va="center", fontsize=7.8, color=MUTED, linespacing=1.3,
                transform=ax.transAxes)

    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "graphical_abstract.pdf")
    fig.savefig(FIGURES / "graphical_abstract.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    main()
