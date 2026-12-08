"""E6 - Robustness to the preference assumption: harmonious, conflicting and random groups.

|V| = 30, S = 3, |K| in {4, 8}, 10 seeds; MILP, greedy and SA. Reports utilities, fairness
(min/mean), heuristic gaps and MILP runtime per group type, i.e. whether the conclusions of E1-E3
depend on how the synthetic preferences were generated.

Usage:  python -m experiments.e6_group_types [--plot] [--quick]
Outputs: results/e6_group_types.csv, results/e6_summary.csv, figures/e6_group_types.pdf
"""

from __future__ import annotations

import argparse

from experiments.common import FIGURES, RESULTS, ResultFile, make_instance, run_method, write_environment
from src.generator import GROUP_TYPES
from src.instance import discretize

KEY = ["group_type", "n_members", "seed", "method"]


def run(seeds, sizes) -> None:
    write_environment()
    res = ResultFile("e6_group_types.csv", KEY)
    for gt in GROUP_TYPES:
        for K in sizes:
            for seed in seeds:
                D = None
                for m in ("milp", "greedy", "sa"):
                    if res.has(group_type=gt, n_members=K, seed=seed, method=m):
                        continue
                    D = D or discretize(make_instance(30, K, group_type=gt, seed=seed))
                    row = run_method(m, D, 3, seed=seed)
                    res.add({**row, "group_type": gt, "n_members": K, "seed": seed})
                print(f"{gt} K={K} seed={seed} done", flush=True)


def plot() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    df = pd.read_csv(RESULTS / "e6_group_types.csv")
    key = ["group_type", "n_members", "seed"]
    opt = df[df.method == "milp"].set_index(key).objective.rename("opt")
    df = df.join(opt, on=key)
    df["gap_pct"] = 100 * (df.opt - df.objective) / df.opt.abs()
    df["min_over_mean"] = df.u_min / df.u_mean
    summary = df.groupby(["group_type", "n_members", "method"]).agg(
        objective=("objective", "mean"), u_mean=("u_mean", "mean"), u_min=("u_min", "mean"),
        min_over_mean=("min_over_mean", "mean"), gap_pct=("gap_pct", "mean"),
        sa_hit_rate=("gap_pct", lambda g: (g.abs() < 1e-6).mean()), runtime_s=("runtime_s", "mean"))
    summary.to_csv(RESULTS / "e6_summary.csv")
    print(summary.round(3))

    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.2))
    m = df[df.method == "milp"].groupby(["group_type", "n_members"])[["u_mean", "u_min"]].mean().unstack()
    m.u_mean.plot.bar(ax=a1, rot=0, alpha=0.9)
    m.u_min.plot.bar(ax=a1, rot=0, alpha=0.5, hatch="//", legend=False)
    a1.set_ylabel("utility of MILP plan\n(solid: mean, hatched: min)")
    a1.legend([f"|K|={k}" for k in m.u_mean.columns], fontsize=7)
    h = df[df.method.isin(["greedy", "sa"])].groupby(["group_type", "method"]).gap_pct.mean().unstack()
    h.plot.bar(ax=a2, rot=0)
    a2.set_ylabel("mean gap to MILP optimum [%]")
    for ax in (a1, a2):
        ax.set_xlabel("")
        ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(FIGURES / "e6_group_types.pdf")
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
            run([args.seed], [4])
        else:
            run(list(range(args.seed, args.seed + args.seeds)), [4, 8])
    plot()


if __name__ == "__main__":
    main()
