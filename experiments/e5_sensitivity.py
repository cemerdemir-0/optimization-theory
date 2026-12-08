"""E5 - Sensitivity of the budget constraint: LP shadow prices vs. the real integer effect.

For each instance the budget of the poorest member B is swept (all other budgets unchanged). We record
the MILP optimum z*(B), the LP relaxation value z_LP(B) and the LP dual (shadow price) of the binding
budget constraint. The dual predicts dz/dB; for the LP it is exact locally, for the integer problem the
value function is a step function, so the dual is only an approximation. We measure how good it is:
predicted change dual * dB vs. actual MILP change.

|V| = 30, |K| = 4, S = 3, conflicting group, 10 seeds, B in 150..1000 TL.

Usage:  python -m experiments.e5_sensitivity [--plot] [--quick]
Outputs: results/e5_sensitivity.csv, results/e5_summary.csv, figures/e5_budget.pdf
"""

from __future__ import annotations

import argparse
from dataclasses import replace

import numpy as np

from experiments.common import FIGURES, RESULTS, ResultFile, make_instance, write_environment
from src.instance import discretize
from src.model_milp import solve_milp

KEY = ["seed", "budget"]
BUDGETS = list(range(150, 1001, 50))


def run(seeds, budgets) -> None:
    write_environment()
    res = ResultFile("e5_sensitivity.csv", KEY)
    for seed in seeds:
        D0 = None
        for B in budgets:
            if res.has(seed=seed, budget=B):
                continue
            D0 = D0 or discretize(make_instance(30, 4, seed=seed))
            poor = int(np.argmin(D0.budget))
            budget = D0.budget.copy()
            budget[poor] = B
            budget = np.maximum(budget, B)  # B stays the minimum budget
            D = replace(D0, budget=budget)
            mip = solve_milp(D, S=3)
            lp = solve_milp(D, S=3, relax=True)
            # each member pays the same, so only the tightest budget(s) can bind; sum their duals
            dual = sum(v for k, v in lp.duals.items() if k.startswith("budget_"))
            cost = float(sum(D.price[v] for v, _ in mip.itinerary))
            res.add(dict(seed=seed, budget=B, poor_member=poor, milp_obj=mip.objective,
                         milp_status=mip.status, lp_obj=lp.objective, budget_dual=dual,
                         plan_cost=cost, itinerary=" ".join(f"{v}@{t}" for v, t in mip.itinerary)))
        print(f"seed={seed} done", flush=True)


def plot() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    df = pd.read_csv(RESULTS / "e5_sensitivity.csv").sort_values(["seed", "budget"])
    rows = []
    for seed, g in df.groupby("seed"):
        g = g.reset_index(drop=True)
        for i in range(len(g) - 1):
            dB = g.budget[i + 1] - g.budget[i]
            rows.append(dict(seed=seed, budget=g.budget[i], predicted=g.budget_dual[i] * dB,
                             lp_actual=g.lp_obj[i + 1] - g.lp_obj[i], milp_actual=g.milp_obj[i + 1] - g.milp_obj[i],
                             dual_positive=g.budget_dual[i] > 1e-9))
    steps = pd.DataFrame(rows)
    steps["lp_error"] = (steps.predicted - steps.lp_actual).abs()
    steps["milp_error"] = (steps.predicted - steps.milp_actual).abs()
    b = steps[steps.dual_positive]
    summary = pd.DataFrame([dict(
        steps=len(steps), steps_with_binding_budget=len(b),
        lp_mean_abs_error=b.lp_error.mean(), milp_mean_abs_error=b.milp_error.mean(),
        milp_no_change_while_dual_positive=(b.milp_actual.abs() < 1e-9).mean(),
        dual_underestimates_milp=(b.milp_actual > b.predicted + 1e-9).mean())])
    summary.to_csv(RESULTS / "e5_summary.csv", index=False)
    print(summary.round(3).to_string(index=False))

    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.4))
    seed = df.seed.min()
    g = df[df.seed == seed]
    a1.step(g.budget, g.milp_obj, where="post", label="MILP optimum $z^*(B)$")
    a1.plot(g.budget, g.lp_obj, marker=".", label="LP relaxation $z_{LP}(B)$")
    a1.set_xlabel("budget of the poorest member B [TL]")
    a1.set_ylabel("objective")
    a1.set_title(f"instance seed {seed}", fontsize=9)
    a1.legend(fontsize=7)
    a2.scatter(b.predicted, b.milp_actual, s=12, label="MILP change", alpha=0.7)
    a2.scatter(b.predicted, b.lp_actual, s=12, marker="x", label="LP change", alpha=0.7)
    lim = [0, max(b.predicted.max(), b.milp_actual.max(), 1e-3) * 1.05]
    a2.plot(lim, lim, ls=":", color="black", lw=1, label="prediction = actual")
    a2.set_xlabel("predicted change  (dual x 50 TL)")
    a2.set_ylabel("actual change of objective")
    a2.legend(fontsize=7)
    for ax in (a1, a2):
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURES / "e5_budget.pdf")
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
            run([args.seed], BUDGETS[::4])
        else:
            run(list(range(args.seed, args.seed + args.seeds)), BUDGETS)
    plot()


if __name__ == "__main__":
    main()
