"""Example plan on the Antalya map: the same group and venues under clear weather and under evening rain.

Default setting of the experiments (|V| = 30, |K| = 4, S = 3, conflicting group, rush hour), instance seed 0,
solved to optimality with the MILP for both weather scenarios.

Usage:  python -m experiments.example_plan [--seed 0] [--plot]
--plot redraws the committed plans without solving. Use it for the paper figure: the clear-weather instance has
several optimal plans with the same objective (shifted start times), and the solver may return another one on
another platform.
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


def _committed_itinerary(weather: str, delta: int) -> list[tuple[int, int]]:
    """Plan stored in results/example_plan.csv as (venue, start slot) pairs; the horizon starts at 18:00."""
    with (RESULTS / "example_plan.csv").open(newline="", encoding="utf-8") as f:
        rows = sorted((r for r in csv.DictReader(f) if r["scenario"] == weather), key=lambda r: int(r["stop"]))
    minutes = [int(r["start"][:2]) * 60 + int(r["start"][3:]) - 18 * 60 for r in rows]
    return [(int(r["venue"]), m // delta) for r, m in zip(rows, minutes)]


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--plot", action="store_true", help="redraw the committed plans (seed 0) without solving")
    args = ap.parse_args()
    if args.plot and args.seed != 0:
        ap.error("--plot redraws the committed plans, which use seed 0")

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharex=True, sharey=True)
    rows = []
    for ax, (weather, label) in zip(axes, WEATHERS):
        inst = make_instance(30, 4, weather=weather, seed=args.seed)
        D = discretize(inst)
        if args.plot:
            itinerary = _committed_itinerary(weather, D.delta)
        else:
            res = solve_milp(D, S=3)
            assert res.status == "Optimal Solution Found"
            itinerary = res.itinerary
        ev = evaluate(D, itinerary, max_stops=3)
        assert ev.feasible
        plot_route(inst, D, itinerary, ax=ax, title=f"{label}: objective {ev.objective:.2f}")
        for r in itinerary_table(inst, D, itinerary):
            rows.append({"scenario": weather, **r})
        print(weather, [(r["name"], r["category"], r["start"], r["end"]) for r in itinerary_table(inst, D, itinerary)])
    handles, labels = axes[0].get_legend_handles_labels()
    for ax in axes:
        if ax.get_legend():
            ax.get_legend().remove()
    fig.legend(handles, labels, loc="lower center", ncol=8, fontsize=7, frameon=False)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "example_plan.pdf")
    plt.close(fig)
    if args.plot:
        return

    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "example_plan.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
