"""E7 - Time resolution: slot length Delta in {5, 10, 15, 30} minutes.

Smaller slots describe opening hours, travel and weather more precisely but multiply the number of
time-indexed variables. |V| = 30, |K| = 4, S = 3, 5 seeds; MILP (flow) with the usual time limit,
plus SA. Every plan is additionally re-scored at the finest resolution (5 min) so that plan quality
is comparable across Delta: coarse slots round travel times up, so a plan that is optimal at 30 min
can be improved or can even become infeasible when checked at 5 min.

Units: alpha and beta are penalties *per slot* (docs/model.md), so they are scaled by Delta / 15 for
every Delta. The penalty per minute is then the same as in all other experiments (alpha = 0.5 per
15 min), and objectives at different Delta are on one scale.

Usage:  python -m experiments.e7_time_resolution [--plot] [--quick]
Outputs: results/e7_time_resolution.csv, results/e7_summary.csv, figures/e7_resolution.pdf
"""

from __future__ import annotations

import argparse

from experiments.common import FIGURES, RESULTS, ResultFile, make_instance, run_method, write_environment
from src.instance import discretize
from src.solution import evaluate

KEY = ["delta", "seed", "method"]
DELTAS = [5, 10, 15, 30]
FINE = 5
ALPHA, BETA, REF_DELTA = 0.5, 0.25, 15  # per REF_DELTA minutes, as in the other experiments


def penalties(delta: int) -> dict:
    """alpha, beta per slot of length delta (same penalty per minute for every delta)."""
    return dict(alpha=ALPHA * delta / REF_DELTA, beta=BETA * delta / REF_DELTA)


def rescore_fine(inst, plan, delta):
    """Map a plan from Delta-slots to 5-min slots and evaluate it there (same clock times)."""
    Df = discretize(inst, FINE)
    fine_plan = [(v, t * delta // FINE) for v, t in plan]
    ev = evaluate(Df, fine_plan, max_stops=3, **penalties(FINE))
    return ev.feasible, (ev.objective if ev.feasible else None)


def run(seeds, deltas) -> None:
    write_environment()
    res = ResultFile("e7_time_resolution.csv", KEY)
    for seed in seeds:
        inst = make_instance(30, 4, seed=seed)
        for delta in deltas:
            D = None
            for m in ("milp", "sa"):
                if res.has(delta=delta, seed=seed, method=m):
                    continue
                D = D or discretize(inst, delta)
                row = run_method(m, D, 3, seed=seed, **penalties(delta))
                plan = [tuple(map(int, s.split("@"))) for s in row["itinerary"].split()]
                feas, obj = rescore_fine(inst, plan, delta)
                res.add({**row, "delta": delta, "seed": seed, "fine_feasible": feas, "fine_objective": obj})
                print(f"seed={seed} delta={delta} {m} obj={row['objective']:.3f} fine={obj} "
                      f"t={row['runtime_s']:.1f}s {row.get('status', '')}", flush=True)


def plot() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    df = pd.read_csv(RESULTS / "e7_time_resolution.csv")
    summary = df.groupby(["delta", "method"]).agg(
        runtime_s=("runtime_s", "mean"), n_binary=("n_binary", "mean"), n_continuous=("n_continuous", "mean"),
        objective=("objective", "mean"), fine_objective=("fine_objective", "mean"),
        fine_feasible=("fine_feasible", "mean"), proven_optimal=("optimal", lambda s: (s.astype(str) == "True").mean()))
    summary.to_csv(RESULTS / "e7_summary.csv")
    print(summary.round(3))

    FIGURES.mkdir(parents=True, exist_ok=True)
    m = summary.xs("milp", level="method")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.2))
    a1.plot(m.index, m.runtime_s, marker="o", label="MILP runtime [s]")
    a1.plot(m.index, m.n_binary + m.n_continuous, marker="s", label="MILP variables")
    a1.set_yscale("log")
    a1.set_xlabel(r"slot length $\Delta$ [min]")
    a1.legend(fontsize=7)
    for meth, g in summary.groupby(level="method"):
        g = g.droplevel("method")
        a2.plot(g.index, g.fine_objective, marker="o", label=f"{meth}: re-scored at 5 min")
    a2.set_xlabel(r"slot length $\Delta$ [min]")
    a2.set_ylabel("objective at 5-min resolution")
    a2.legend(fontsize=7)
    for ax in (a1, a2):
        ax.set_xticks(DELTAS)
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURES / "e7_resolution.pdf")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()
    if not args.plot:
        if args.quick:
            run([args.seed], [15, 30])
        else:
            run(list(range(args.seed, args.seed + args.seeds)), DELTAS)
    plot()


if __name__ == "__main__":
    main()
