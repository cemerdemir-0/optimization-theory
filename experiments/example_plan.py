"""Example plan on the Antalya map: the same group and venues under clear weather and under evening rain.

Default setting of the experiments (|V| = 30, |K| = 4, S = 3, conflicting group, rush hour), instance seed 0,
solved to optimality with the MILP for both weather scenarios.

Usage:  python -m experiments.example_plan [--seed 0]
Outputs: figures/example_plan.pdf, results/example_plan.csv
"""

from __future__ import annotations

import argparse
import csv

from experiments.common import FIGURES, RESULTS, make_instance
from src.instance import discretize
from src.model_milp import solve_milp
from src.plotting import itinerary_table, plot_route
from src.solution import evaluate

WEATHERS = (("clear", "clear weather"), ("evening_rain", "rain 20:00-22:00"))


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharex=True, sharey=True)
    rows = []
    for ax, (weather, label) in zip(axes, WEATHERS):
        inst = make_instance(30, 4, weather=weather, seed=args.seed)
        D = discretize(inst)
        res = solve_milp(D, S=3)
        ev = evaluate(D, res.itinerary, max_stops=3)
        assert res.status == "Optimal Solution Found" and ev.feasible
        plot_route(inst, D, res.itinerary, ax=ax, title=f"{label}: objective {ev.objective:.2f}")
        for r in itinerary_table(inst, D, res.itinerary):
            rows.append({"weather": weather, **r})
        print(weather, [(r["name"], r["category"], r["start"], r["end"]) for r in itinerary_table(inst, D, res.itinerary)])
    handles, labels = axes[0].get_legend_handles_labels()
    for ax in axes:
        if ax.get_legend():
            ax.get_legend().remove()
    fig.legend(handles, labels, loc="lower center", ncol=8, fontsize=7, frameon=False)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "example_plan.pdf")
    plt.close(fig)

    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "example_plan.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
