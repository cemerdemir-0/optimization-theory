"""E3 - Price of fairness: average utility vs. utility of the least happy member as lambda varies.

lambda in {0, 0.1, ..., 1} (0 = least misery, 1 = utilitarian), |V| = 30, |K| = 4, S = 3,
conflicting group, 10 seeds, exact MILP. Per instance the "price of fairness" is the relative loss
of mean utility when moving from lambda = 1 to lambda = 0, and the "price of efficiency" the loss of
minimum utility in the other direction.

Usage:  python -m experiments.e3_fairness [--plot] [--quick]
Outputs: results/e3_fairness.csv, results/e3_summary.csv, figures/e3_pareto.pdf
"""

from __future__ import annotations

import argparse

import numpy as np

from experiments.common import FIGURES, RESULTS, ResultFile, make_instance, run_method, write_environment
from src.instance import discretize

KEY = ["group_type", "seed", "lam"]
LAMBDAS = [round(x, 1) for x in np.linspace(0, 1, 11)]


def run(seeds, lambdas, group_types) -> None:
    write_environment()
    res = ResultFile("e3_fairness.csv", KEY)
    for gt in group_types:
        for seed in seeds:
            D = None
            for lam in lambdas:
                if res.has(group_type=gt, seed=seed, lam=lam):
                    continue
                D = D or discretize(make_instance(30, 4, group_type=gt, seed=seed))
                row = run_method("milp", D, 3, lam=lam, seed=seed)
                res.add({**row, "group_type": gt, "seed": seed, "lam": lam})
            print(f"{gt} seed={seed} done", flush=True)


def plot() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    df = pd.read_csv(RESULTS / "e3_fairness.csv")
    rows = []
    for (gt, seed), g in df.groupby(["group_type", "seed"]):
        g = g.set_index("lam")
        if 0.0 not in g.index or 1.0 not in g.index:
            continue
        rows.append(dict(group_type=gt, seed=seed,
                         price_of_fairness_pct=100 * (g.u_mean[1.0] - g.u_mean[0.0]) / abs(g.u_mean[1.0]),
                         price_of_efficiency_pct=100 * (g.u_min[0.0] - g.u_min[1.0]) / abs(g.u_min[0.0]),
                         plans_changed=int((g.itinerary != g.itinerary[1.0]).sum())))
    per = pd.DataFrame(rows)
    per.to_csv(RESULTS / "e3_summary.csv", index=False)
    print(per.groupby("group_type")[["price_of_fairness_pct", "price_of_efficiency_pct", "plans_changed"]]
          .agg(["mean", "max"]).round(2))

    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.4))
    d = df[df.group_type == "conflicting"]
    for seed, g in d.groupby("seed"):
        g = g.sort_values("lam")
        a1.plot(g.u_min, g.u_mean, marker="o", ms=3, lw=1, alpha=0.7)
    a1.set_xlabel("utility of least happy member  min$_k U_k$")
    a1.set_ylabel("mean utility")
    a1.set_title("Pareto fronts (one line per instance)", fontsize=9)
    m = d.groupby("lam")[["u_mean", "u_min"]].mean()
    a2.plot(m.index, m.u_mean, marker="o", label="mean utility")
    a2.plot(m.index, m.u_min, marker="s", label="min utility")
    a2.set_xlabel(r"$\lambda$  (0 = least misery, 1 = utilitarian)")
    a2.set_ylabel("utility (mean over instances)")
    for ax in (a1, a2):
        ax.grid(alpha=0.3)
    a2.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "e3_pareto.pdf")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()
    if not args.plot:
        if args.quick:
            run([args.seed], [0.0, 0.5, 1.0], ["conflicting"])
        else:
            run(list(range(args.seed, args.seed + args.seeds)), LAMBDAS, ["conflicting", "harmonious"])
    plot()


if __name__ == "__main__":
    main()
