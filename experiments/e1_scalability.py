"""E1 - Scalability: where does the exact MILP stop being practical, and how do the heuristics compare?

Four sweeps on real Antalya data (OSM venues + road travel times), 5 seeds each:
  venues       |V| in 10..200, |K| = 4, S = 3          methods: milp, lp, greedy, sa
  stops        S in 1..4, |V| = 30, |K| = 4            methods: milp, lp, greedy, sa (+ enum for S = 1)
  members      |K| in 3..12, |V| = 30, S = 3           methods: milp, lp, greedy, sa
  formulation  |V| in 10..30, |K| = 4, S = 3           methods: milp + lp in "bigM" and "flow"
MILP runs are capped at MILP_TIME_LIMIT seconds; such runs are reported as "time limit".

Usage:
    python -m experiments.e1_scalability            # run (resumable) and plot
    python -m experiments.e1_scalability --plot     # only redraw figures from results/e1_scalability.csv
    python -m experiments.e1_scalability --quick    # 1 seed, small sizes (smoke test)
Outputs: results/e1_scalability.csv, figures/e1_*.pdf
"""

from __future__ import annotations

import argparse

from experiments.common import FIGURES, MILP_TIME_LIMIT, RESULTS, ResultFile, make_instance, run_method, write_environment
from src.instance import discretize

KEY = ["sweep", "n_venues", "n_members", "S", "seed", "method", "formulation"]


def sweeps(quick: bool) -> list[tuple[str, int, int, int, list[tuple[str, str]]]]:
    """(sweep, |V|, |K|, S, [(method, formulation)])"""
    main = [("milp", "flow"), ("lp", "flow"), ("greedy", "-"), ("sa", "-")]
    venues = [10, 20, 30] if quick else [10, 20, 30, 50, 100, 150, 200]
    stops = [1, 2, 3] if quick else [1, 2, 3, 4]
    members = [3, 6] if quick else [3, 6, 9, 12]
    forms = [10, 15] if quick else [10, 15, 20, 30]
    out = [("venues", v, 4, 3, main) for v in venues]
    out += [("stops", 30, 4, s, main + ([("enum", "-")] if s == 1 else [])) for s in stops]
    out += [("members", 30, k, 3, main) for k in members]
    out += [("formulation", v, 4, 3, [(m, f) for f in ("bigM", "flow") for m in ("milp", "lp")]) for v in forms]
    return out


def run(seeds: list[int], quick: bool) -> None:
    write_environment()
    res = ResultFile("e1_scalability.csv", KEY)
    for sweep, V, K, S, methods in sweeps(quick):
        for seed in seeds:
            todo = [(m, f) for m, f in methods
                    if not res.has(sweep=sweep, n_venues=V, n_members=K, S=S, seed=seed, method=m, formulation=f)]
            if not todo:
                continue
            D = discretize(make_instance(V, K, seed=seed))
            for method, form in todo:
                row = run_method(method, D, S, seed=seed, formulation=form if form != "-" else "flow")
                row.update(sweep=sweep, n_venues=V, n_members=K, S=S, seed=seed, formulation=form)
                res.add(row)
                print(f"{sweep:11} V={V:<4}K={K:<3}S={S} seed={seed} {method:6} {form:5} "
                      f"obj={row.get('objective')} t={row['runtime_s']:.2f}s {row.get('status', '')}", flush=True)


def plot() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    import pandas as pd

    df = pd.read_csv(RESULTS / "e1_scalability.csv")
    FIGURES.mkdir(parents=True, exist_ok=True)
    colors = {"milp": "#2b6cb0", "lp": "#718096", "greedy": "#dd6b20", "sa": "#2f855a", "enum": "#6b46c1"}
    labels = {"milp": "MILP (B&B)", "lp": "LP relaxation", "greedy": "Greedy", "sa": "Simulated annealing",
              "enum": "Enumeration"}

    # reference value per instance: best feasible objective found by any method
    inst = ["sweep", "n_venues", "n_members", "S", "seed"]
    feas = df[(df.method != "lp") & (df.feasible.astype(str) == "True")]
    best = feas.groupby(inst).objective.max().rename("best")
    df = df.join(best, on=inst)
    df["gap_pct"] = 100 * (df.best - df.objective) / df.best.abs()

    for sweep, xcol, xlabel in (("venues", "n_venues", "number of candidate venues |V|"),
                                ("stops", "S", "number of stops S"),
                                ("members", "n_members", "group size |K|")):
        d = df[df.sweep == sweep]
        if d.empty:
            continue
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.4))
        for m in ["milp", "lp", "greedy", "sa", "enum"]:
            g = d[d.method == m].groupby(xcol)
            if not len(g):
                continue
            a1.errorbar(g.runtime_s.mean().index, g.runtime_s.mean(), yerr=g.runtime_s.std().fillna(0),
                        marker="o", ms=4, capsize=2, color=colors[m], label=labels[m])
            if m != "lp":
                a2.plot(g.gap_pct.mean().index, g.gap_pct.mean(), marker="o", ms=4, color=colors[m], label=labels[m])
        if sweep == "venues":
            a1.axhline(MILP_TIME_LIMIT, ls=":", color="black", lw=1, label="MILP time limit")
            tl = d[(d.method == "milp") & (d.optimal.astype(str) != "True")]
            if len(tl):
                a1.scatter(tl[xcol], tl.runtime_s, marker="x", color="red", zorder=5, label="not proven optimal")
        a1.set_yscale("log")
        for ax in (a1, a2):
            ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        a1.set_xlabel(xlabel)
        a1.set_ylabel("runtime [s] (log)")
        a2.set_xlabel(xlabel)
        a2.set_ylabel("gap to best found [%]")
        a1.legend(fontsize=7)
        a2.legend(fontsize=7)
        a1.grid(alpha=0.3)
        a2.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(FIGURES / f"e1_{sweep}.pdf")
        plt.close(fig)

    # formulation strength table: runtime and LP gap, big-M vs flow
    d = df[df.sweep == "formulation"]
    if not d.empty:
        mip = d[d.method == "milp"].set_index(["n_venues", "seed", "formulation"]).objective
        lp = d[d.method == "lp"].set_index(["n_venues", "seed", "formulation"]).objective
        d2 = d[d.method == "milp"].copy()
        d2["lp_gap_pct"] = [100 * (lp[(v, s, f)] - mip[(v, s, f)]) / abs(mip[(v, s, f)])
                            for v, s, f in zip(d2.n_venues, d2.seed, d2.formulation)]
        table = d2.groupby(["n_venues", "formulation"]).agg(runtime_s=("runtime_s", "mean"),
                                                            lp_gap_pct=("lp_gap_pct", "mean"),
                                                            n_continuous=("n_continuous", "mean")).unstack()
        table.round(2).to_csv(RESULTS / "e1_formulation_table.csv")
        print(table.round(2))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=0, help="first seed")
    ap.add_argument("--seeds", type=int, default=5, help="number of seeds")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--plot", action="store_true", help="only redraw figures")
    args = ap.parse_args()
    if not args.plot:
        n = 1 if args.quick else args.seeds
        run(list(range(args.seed, args.seed + n)), args.quick)
    plot()


if __name__ == "__main__":
    main()
