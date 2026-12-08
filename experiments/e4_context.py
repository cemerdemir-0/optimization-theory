"""E4 - Context: how do weather and traffic change the plan and its value?

The same instances (|V| = 30, |K| = 4, S = 3, 10 seeds) are solved exactly under every combination
of weather {clear, evening_rain, storm, all_rain} and traffic {none, rush_hour}. Compared with the
clear / no-traffic plan we report the utility lost, the number of outdoor stops, travel time and
whether the plan changed. A second part measures the value of using the forecast at all: the plan
made for a clear evening is re-evaluated under the real weather (it may become infeasible).

Usage:  python -m experiments.e4_context [--plot] [--quick]
Outputs: results/e4_context.csv, results/e4_summary.csv, figures/e4_context.pdf
"""

from __future__ import annotations

import argparse

from experiments.common import FIGURES, RESULTS, ResultFile, make_instance, run_method, write_environment
from src.instance import discretize
from src.solution import evaluate

KEY = ["seed", "weather", "traffic"]
WEATHERS = ["clear", "evening_rain", "storm", "all_rain"]
TRAFFICS = ["none", "rush_hour"]


def parse(itinerary: str) -> list[tuple[int, int]]:
    return [tuple(map(int, s.split("@"))) for s in str(itinerary).split()] if isinstance(itinerary, str) else []


def run(seeds, weathers, traffics) -> None:
    write_environment()
    res = ResultFile("e4_context.csv", KEY)
    for seed in seeds:
        base_plan = None
        for traffic in traffics:
            for weather in weathers:
                if res.has(seed=seed, weather=weather, traffic=traffic):
                    continue
                inst = make_instance(30, 4, weather=weather, traffic=traffic, seed=seed)
                D = discretize(inst)
                row = run_method("milp", D, 3, seed=seed)
                plan = parse(row["itinerary"])
                if weather == "clear" and traffic == "none":
                    base_plan = plan
                row.update(seed=seed, weather=weather, traffic=traffic,
                           outdoor_stops=sum(inst.venues[v].outdoor for v, _ in plan),
                           travel_mean_slots=float(evaluate(D, plan, max_stops=3).travel_slots.mean()))
                # forecast ignored: the clear/no-traffic plan executed in this context
                if base_plan is None:
                    clear = discretize(make_instance(30, 4, weather="clear", traffic="none", seed=seed))
                    base_plan = parse(run_method("milp", clear, 3, seed=seed)["itinerary"])
                ev = evaluate(D, base_plan, max_stops=3)
                row.update(naive_feasible=ev.feasible, naive_objective=ev.objective if ev.feasible else None,
                           naive_violations="; ".join(ev.violations))
                res.add(row)
        print(f"seed={seed} done", flush=True)


def plot() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    df = pd.read_csv(RESULTS / "e4_context.csv")
    base = df[(df.weather == "clear") & (df.traffic == "none")].set_index("seed")
    df = df.join(base.objective.rename("base_obj"), on="seed").join(base.itinerary.rename("base_plan"), on="seed")
    df["loss_pct"] = 100 * (df.base_obj - df.objective) / df.base_obj.abs()
    df["changed"] = df.itinerary != df.base_plan
    summary = df.groupby(["traffic", "weather"]).agg(
        objective=("objective", "mean"), loss_pct=("loss_pct", "mean"), plan_changed=("changed", "mean"),
        outdoor_stops=("outdoor_stops", "mean"), travel_slots=("travel_mean_slots", "mean"),
        clear_plan_still_feasible=("naive_feasible", "mean")).reindex(
        [(t, w) for t in TRAFFICS for w in WEATHERS])
    summary.to_csv(RESULTS / "e4_summary.csv")
    print(summary.round(2))

    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.2))
    x = range(len(WEATHERS))
    for i, t in enumerate(TRAFFICS):
        s = summary.loc[t]
        a1.bar([xi + 0.38 * i for xi in x], s.loss_pct, width=0.38, label=f"traffic: {t}")
        a2.bar([xi + 0.38 * i for xi in x], s.outdoor_stops, width=0.38, label=f"traffic: {t}")
    for ax, lab in ((a1, "utility lost vs. clear/no traffic [%]"), (a2, "outdoor stops in optimal plan")):
        ax.set_xticks([xi + 0.19 for xi in x], WEATHERS, fontsize=8)
        ax.set_ylabel(lab)
        ax.grid(alpha=0.3, axis="y")
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "e4_context.pdf")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()
    if not args.plot:
        n = 1 if args.quick else args.seeds
        run(list(range(args.seed, args.seed + n)), WEATHERS, TRAFFICS)
    plot()


if __name__ == "__main__":
    main()
