"""Time-indexed MILP for context-aware group itinerary planning (docs/model.md, sections 5-7).

Solved with PuLP + CBC (branch and bound) by default; HiGHS is available as an alternative.
``relax=True`` builds the LP relaxation (all x continuous), used for the upper bound and for
dual values (shadow prices) in the sensitivity analysis.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import pulp

from src.instance import Discretized
from src.solution import Stop


@dataclass
class MilpResult:
    status: str
    objective: float | None
    itinerary: list[Stop]
    runtime_s: float
    n_binary: int
    n_continuous: int
    n_constraints: int
    duals: dict[str, float] = field(default_factory=dict)  # only for the LP relaxation


def _solver(name: str, time_limit: float | None, msg: bool):
    if name == "cbc":
        return pulp.PULP_CBC_CMD(msg=msg, timeLimit=time_limit)
    if name == "highs":
        return pulp.HiGHS(msg=msg, timeLimit=time_limit)
    raise ValueError(f"unknown solver {name!r}")


def build_model(D: Discretized, S: int, alpha: float = 0.5, lam: float = 0.5, relax: bool = False,
                arc_neighbors: int | None = None, formulation: str = "flow", beta: float = 0.25):
    """Build the PuLP model. Returns (problem, x-variable dict).

    formulation:
      "bigM" - compact linking z >= x + y - 1 and a big-M time constraint per stop (docs/model.md, 7).
      "flow" - arcs form a flow between consecutive stops and time feasibility is enforced per
               start slot without big-M (docs/model.md, 7.1). Same integer solutions, tighter LP.

    arc_neighbors: if given, arcs u -> v are only created for the n nearest venues v of u
    (free-flow travel time). This is a heuristic restriction for large instances (docs/model.md, 8).
    """
    if not 0 <= beta <= alpha:
        # idle = span - visits - travel, so travel enters U with weight -(alpha - beta);
        # beta <= alpha keeps that weight non-positive, which the z-linearization relies on
        raise ValueError("require 0 <= beta <= alpha")
    if formulation not in ("bigM", "flow"):
        raise ValueError(f"unknown formulation {formulation!r}")
    K, V = D.p.shape
    cat = pulp.LpContinuous if relax else pulp.LpBinary
    prob = pulp.LpProblem("group_itinerary", pulp.LpMaximize)

    # ---- x[s, v, t] for admissible start slots only (weather/opening/arrival eliminated)
    x = {(s, v, t): pulp.LpVariable(f"x_{s}_{v}_{t}", 0, 1, cat)
         for s in range(S) for v in range(V) for t in D.admissible_at_stop(s, v)}
    xs = {(s, v): [x[s, v, t] for t in D.admissible_at_stop(s, v)] for s in range(S) for v in range(V)}
    y = {(s, v): pulp.lpSum(xs[s, v]) for s in range(S) for v in range(V)}
    a = {s: pulp.lpSum(y[s, v] for v in range(V)) for s in range(S)}
    tau = {s: pulp.lpSum(t * x[s, v, t] for v in range(V) for t in D.admissible_at_stop(s, v))
           for s in range(S)}

    # ---- arcs z[s, u, t, v]: stop s = (u, t) and stop s+1 = v
    if arc_neighbors is not None:
        free = D.d[-1]  # last departure slot = least congestion, used only for ranking neighbors
        neighbors = {u: [v for v in sorted(range(V), key=lambda v: free[u, v]) if v != u][:arc_neighbors]
                     for u in range(V)}
    else:
        neighbors = {u: [v for v in range(V) if v != u] for u in range(V)}
    def arrival(u: int, t: int, v: int) -> int:
        depart = t + D.dur[u]
        return int(depart + D.d[depart, u, v])

    z = {}
    for s in range(S - 1):
        for u in range(V):
            for t in D.admissible_at_stop(s, u):
                for v in neighbors[u]:
                    nxt = D.admissible_at_stop(s + 1, v)
                    if not nxt:
                        continue
                    # flow formulation: skip arcs that can never be on time (pure preprocessing)
                    if formulation == "flow" and nxt[-1] < arrival(u, t, v):
                        continue
                    z[s, u, t, v] = pulp.LpVariable(f"z_{s}_{u}_{t}_{v}", 0, 1)
    # ---- last-stop indicators l[s, v, t]
    l = {(s, v, t): pulp.LpVariable(f"l_{s}_{v}_{t}", 0, 1) for (s, v, t) in x}
    U = [pulp.LpVariable(f"U_{k}") for k in range(K)]
    eta = pulp.LpVariable("eta")

    # ---- objective
    prob += lam * (1.0 / K) * pulp.lpSum(U) + (1 - lam) * eta

    # ---- utility definitions and fairness epigraph
    shared = pulp.lpSum(int(D.d[t + D.dur[u], u, v]) * zv for (s, u, t, v), zv in z.items())
    # idle time of the group: end of the last visit - start of the first - visits - shared travel
    end_last = pulp.lpSum((t + int(D.dur[v])) * lv for (s, v, t), lv in l.items())
    visits = pulp.lpSum(int(D.dur[v]) * y[s, v] for s in range(S) for v in range(V))
    idle = end_last - tau[0] - visits - shared
    for k in range(K):
        enjoy = pulp.lpSum(float(D.p[k, v]) * y[s, v] for s in range(S) for v in range(V))
        home_first = pulp.lpSum(int(D.h[t, k, v]) * x[0, v, t] for v in range(V)
                                for t in D.admissible_at_stop(0, v))
        last_home = pulp.lpSum(int(D.h[t + D.dur[v], k, v]) * lv for (s, v, t), lv in l.items())
        prob += U[k] == enjoy - alpha * (home_first + last_home + shared) - beta * idle, f"utility_{k}"
        prob += eta <= U[k], f"fairness_{k}"

    # ---- itinerary structure (1)-(5)
    for s in range(S):
        prob += a[s] <= 1, f"one_venue_per_stop_{s}"
    for s in range(S - 1):
        prob += a[s + 1] <= a[s], f"no_gaps_{s}"
    prob += a[0] == 1, "at_least_one_stop"
    for v in range(V):
        prob += pulp.lpSum(y[s, v] for s in range(S)) <= 1, f"venue_once_{v}"
    for c in sorted(set(D.category)):
        members = [v for v in range(V) if D.category[v] == c]
        prob += pulp.lpSum(y[s, v] for s in range(S) for v in members) <= 1, f"category_{c}"

    if formulation == "bigM":
        # ---- linking (6), (7)
        for (s, u, t, v), zv in z.items():
            prob += zv >= x[s, u, t] + y[s + 1, v] - 1, f"arc_{s}_{u}_{t}_{v}"
        for (s, v, t), lv in l.items():
            nxt = a[s + 1] if s < S - 1 else 0
            prob += lv >= x[s, v, t] - nxt, f"last_{s}_{v}_{t}"

        # ---- time feasibility (8)
        M = D.T + int(D.dur.max()) + int(D.d.max())
        for s in range(S - 1):
            travel_s = pulp.lpSum(int(D.d[t + D.dur[u], u, v]) * zv
                                  for (ss, u, t, v), zv in z.items() if ss == s)
            prob += (tau[s + 1] >= tau[s] + pulp.lpSum(int(D.dur[v]) * y[s, v] for v in range(V))
                     + travel_s - M * (1 - a[s + 1])), f"time_{s}"
            # with arc pruning, a successor outside the neighbor list must be impossible
            if arc_neighbors is not None:
                for u in range(V):
                    allowed = set(neighbors[u])
                    for v in range(V):
                        if v != u and v not in allowed and xs[s + 1, v] and xs[s, u]:
                            prob += y[s, u] + y[s + 1, v] <= 1, f"pruned_{s}_{u}_{v}"
    else:
        # ---- flow linking (6'): each used stop s+1 has exactly one incoming arc,
        #      each (u, t) at stop s sends at most one arc
        out_arcs: dict = {}
        in_arcs: dict = {}
        for (s, u, t, v), zv in z.items():
            out_arcs.setdefault((s, u, t), []).append(zv)
            in_arcs.setdefault((s, v), []).append(((u, t), zv))
        for (s, u, t), arcs in out_arcs.items():
            prob += pulp.lpSum(arcs) <= x[s, u, t], f"out_{s}_{u}_{t}"
        for s in range(S - 1):
            for v in range(V):
                if xs[s + 1, v]:
                    prob += (pulp.lpSum(zv for _, zv in in_arcs.get((s, v), [])) == y[s + 1, v],
                             f"in_{s}_{v}")
        # ---- time feasibility (8'): starting v at t' needs an incoming arc that arrives by t'
        for s in range(S - 1):
            for v in range(V):
                incoming = in_arcs.get((s, v), [])
                for t2 in D.admissible_at_stop(s + 1, v):
                    on_time = [zv for (u, t), zv in incoming if arrival(u, t, v) <= t2]
                    prob += x[s + 1, v, t2] <= pulp.lpSum(on_time), f"ontime_{s}_{v}_{t2}"
        # ---- last stop (7'): (v, t) is last if it sends no arc
        for (s, v, t), lv in l.items():
            sent = pulp.lpSum(out_arcs.get((s, v, t), [])) if s < S - 1 else 0
            prob += lv >= x[s, v, t] - sent, f"last_{s}_{v}_{t}"

    # ---- budget (9)
    cost = pulp.lpSum(float(D.price[v]) * y[s, v] for s in range(S) for v in range(V))
    for k in range(K):
        prob += cost <= float(D.budget[k]), f"budget_{k}"

    return prob, x


def solve_milp(D: Discretized, S: int = 3, alpha: float = 0.5, lam: float = 0.5, relax: bool = False,
               solver: str = "cbc", time_limit: float | None = None, msg: bool = False,
               arc_neighbors: int | None = None, formulation: str = "flow",
               beta: float = 0.25) -> MilpResult:
    prob, x = build_model(D, S, alpha, lam, relax, arc_neighbors, formulation, beta)
    n_bin = sum(1 for var in prob.variables() if var.cat == pulp.LpInteger)
    n_cont = len(prob.variables()) - n_bin

    start = time.perf_counter()
    prob.solve(_solver(solver, time_limit, msg))
    runtime = time.perf_counter() - start

    # sol_status distinguishes "optimal" from "feasible, stopped by time limit"
    status = pulp.constants.LpSolution.get(prob.sol_status, pulp.LpStatus[prob.status])
    itinerary: list[Stop] = []
    if not relax and prob.sol_status in (pulp.LpSolutionOptimal, pulp.LpSolutionIntegerFeasible):
        chosen = [(s, v, t) for (s, v, t), var in x.items() if (var.value() or 0) > 0.5]
        itinerary = [(v, t) for s, v, t in sorted(chosen)]

    duals = {}
    if relax:
        duals = {name: c.pi for name, c in prob.constraints.items()
                 if name.startswith(("budget_", "fairness_")) and c.pi is not None}

    obj = pulp.value(prob.objective)
    return MilpResult(status, None if obj is None else float(obj), itinerary, runtime,
                      n_bin, n_cont, len(prob.constraints), duals)
