"""E2 - Optimality gap: how far are greedy and simulated annealing from the proven optimum?

Instances where the MILP proves optimality (|V| in {20, 50, 100}, |K| = 4, S = 3, 10 seeds, real data).
Per instance: MILP optimum, LP bound, greedy (both rules) and SA with 5 independent SA seeds at
several iteration budgets (runtime vs. quality trade-off).

Usage:
    python -m experiments.e2_optimality_gap [--plot] [--quick]
Outputs: results/e2_optimality_gap.csv, results/e2_summary.csv, figures/e2_*.pdf
"""

from __future__ import annotations

import argparse

from experiments.common import FIGURES, RESULTS, ResultFile, make_instance, run_method, write_environment
from src.heuristics import greedy, simulated_annealing
from src.instance import discretize

KEY = ["n_venues", "seed", "method", "budget", "sa_seed"]
SA_BUDGETS = [500, 2000, 5000, 20000, 50000]
SA_SEEDS = 5


def run(seeds: list[int], venues: list[int], budgets: list[int], sa_seeds: int) -> None:
    write_environment()
    res = ResultFile("e2_optimality_gap.csv", KEY)
    for V in venues:
        for seed in seeds:
            D = None
            def inst():
                nonlocal D
                if D is None:
                    D = discretize(make_instance(V, 4, seed=seed))
                return D
            base = dict(n_venues=V, n_members=4, S=3, seed=seed)
            for method in ("milp", "lp"):
                if not res.has(n_venues=V, seed=seed, method=method, budget="-", sa_seed="-"):
                    row = run_method(method, inst(), 3, seed=seed)
                    res.add({**base, **row, "budget": "-", "sa_seed": "-"})
            for rule in ("ratio", "gain"):
                m = f"greedy_{rule}"
                if not res.has(n_venues=V, seed=seed, method=m, budget="-", sa_seed="-"):
                    r = greedy(inst(), 3, rule=rule)
                    res.add({**base, "method": m, "objective": r.objective, "runtime_s": r.runtime_s,
                             "feasible": r.evaluation.feasible, "budget": "-", "sa_seed": "-"})
            for b in budgets:
                for k in range(sa_seeds):
                    if res.has(n_venues=V, seed=seed, method="sa", budget=b, sa_seed=k):
                        continue
                    r = simulated_annealing(inst(), 3, n_iter=b, seed=1000 * seed + k)
                    res.add({**base, "method": "sa", "objective": r.objective, "runtime_s": r.runtime_s,
                             "feasible": r.evaluation.feasible, "budget": b, "sa_seed": k})
            print(f"V={V} seed={seed} done", flush=True)


def plot() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    df = pd.read_csv(RESULTS / "e2_optimality_gap.csv")
    milp = df[df.method == "milp"].set_index(["n_venues", "seed"])
    optimal = milp[milp.optimal.astype(str) == "True"].objective.rename("opt")
    lp = df[df.method == "lp"].set_index(["n_venues", "seed"]).objective.rename("lp")
    df = df.join(optimal, on=["n_venues", "seed"]).join(lp, on=["n_venues", "seed"])
    df = df[df.opt.notna()]  # only instances with a proven optimum
    df["gap_pct"] = 100 * (df.opt - df.objective) / df.opt.abs()
    df["hit"] = df.gap_pct.abs() < 1e-6
    df["lp_gap_pct"] = 100 * (df.lp - df.opt) / df.opt.abs()

    rows = []
    for (V, m, b), g in df[df.method != "lp"].groupby(["n_venues", "method", "budget"]):
        rows.append(dict(n_venues=V, method=m, budget=b, runs=len(g), mean_gap_pct=g.gap_pct.mean(),
                         max_gap_pct=g.gap_pct.max(), hit_rate=g.hit.mean(), mean_runtime_s=g.runtime_s.mean()))
    summary = pd.DataFrame(rows)
    lp_rows = df[df.method == "milp"].groupby("n_venues").lp_gap_pct.mean()
    summary.to_csv(RESULTS / "e2_summary.csv", index=False)
    print(summary.round(3).to_string(index=False))
    print("mean LP gap (LP bound vs optimum) [%]:", lp_rows.round(2).to_dict())

    FIGURES.mkdir(parents=True, exist_ok=True)
    sa = summary[summary.method == "sa"].copy()
    sa["budget"] = sa.budget.astype(int)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.4))
    for V, g in sa.groupby("n_venues"):
        g = g.sort_values("budget")
        a1.plot(g.mean_runtime_s, g.mean_gap_pct, marker="o", label=f"SA, |V|={V}")
        a2.plot(g.budget, 100 * g.hit_rate, marker="o", label=f"|V|={V}")
    for V, g in summary[summary.method == "greedy_ratio"].groupby("n_venues"):
        a1.scatter(g.mean_runtime_s, g.mean_gap_pct, marker="s", label=f"greedy, |V|={V}")
    for V, g in df[df.method == "milp"].groupby("n_venues"):
        a1.scatter(g.runtime_s.mean(), 0, marker="*", s=80, label=f"MILP, |V|={V}")
    a1.set_xscale("log")
    a1.set_xlabel("mean runtime [s] (log)")
    a1.set_ylabel("mean gap to optimum [%]")
    a2.set_xscale("log")
    a2.set_xlabel("SA iterations (log)")
    a2.set_ylabel("runs reaching the optimum [%]")
    for ax in (a1, a2):
        ax.grid(alpha=0.3)
        ax.legend(fontsize=6)
    fig.tight_layout()
    fig.savefig(FIGURES / "e2_runtime_vs_gap.pdf")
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
            run([args.seed], [20], [500, 5000], 2)
        else:
            run(list(range(args.seed, args.seed + args.seeds)), [20, 50, 100], SA_BUDGETS, SA_SEEDS)
    plot()


if __name__ == "__main__":
    main()
