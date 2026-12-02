"""Itinerary representation, exact evaluation/validation, and a brute-force solver for tiny instances.

The evaluator is the reference implementation of the objective and constraints in
``docs/model.md``. Every solver (MILP, greedy, simulated annealing) is checked against it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from src.instance import Discretized

Stop = tuple[int, int]  # (venue index, start slot)


@dataclass
class Evaluation:
    feasible: bool
    objective: float = -math.inf
    utilities: np.ndarray | None = None  # (K,) net utility per member
    travel_slots: np.ndarray | None = None  # (K,) total travel per member
    violations: list[str] = field(default_factory=list)


def evaluate(D: Discretized, itinerary: list[Stop], alpha: float = 0.5, lam: float = 0.5,
             max_stops: int | None = None) -> Evaluation:
    """Check all constraints and compute U_k and the objective (docs/model.md, sections 6-7)."""
    viol: list[str] = []
    if not itinerary:
        return Evaluation(False, violations=["empty itinerary (constraint 3)"])
    if max_stops is not None and len(itinerary) > max_stops:
        viol.append(f"{len(itinerary)} stops > S={max_stops}")

    venues = [v for v, _ in itinerary]
    if len(set(venues)) != len(venues):
        viol.append("venue visited twice (constraint 4)")
    cats = [D.category[v] for v in venues]
    if len(set(cats)) != len(cats):
        viol.append("category repeated (constraint 5)")

    for s, (v, t) in enumerate(itinerary):
        if t not in D.admissible_at_stop(s, v):
            viol.append(f"stop {s + 1}: venue {v} not admissible at slot {t} (weather/opening/arrival)")

    K = D.p.shape[0]
    travel = np.zeros(K)
    v0, t0 = itinerary[0]
    travel += D.h[t0, :, v0]  # home -> first (congestion of the arrival slot, as in the model)
    for s in range(len(itinerary) - 1):
        (u, t), (v, t_next) = itinerary[s], itinerary[s + 1]
        depart = t + D.dur[u]
        arrive = depart + D.d[depart, u, v]
        if t_next < arrive:
            viol.append(f"stop {s + 2}: starts at slot {t_next} but group arrives at {arrive} (constraint 8)")
        travel += D.d[depart, u, v]  # shared leg
    vl, tl = itinerary[-1]
    travel += D.h[tl + D.dur[vl], :, vl]  # last -> home

    cost = D.price[venues].sum()
    for k in range(K):
        if cost > D.budget[k] + 1e-9:
            viol.append(f"member {k}: cost {cost:.0f} > budget {D.budget[k]:.0f} (constraint 9)")

    enjoyment = D.p[:, venues].sum(axis=1)
    U = enjoyment - alpha * travel
    obj = lam * U.mean() + (1 - lam) * U.min()
    return Evaluation(not viol, float(obj), U, travel, viol)


def brute_force(D: Discretized, max_stops: int, alpha: float = 0.5, lam: float = 0.5
                ) -> tuple[list[Stop], Evaluation, int]:
    """Exhaustive search over all feasible itineraries. Only for tiny instances (verifier).

    Returns (best itinerary, its evaluation, number of feasible itineraries enumerated).
    """
    V = len(D.category)
    best: tuple[list[Stop], Evaluation] = ([], Evaluation(False))
    count = 0
    min_budget = D.budget.min()

    def extend(itin: list[Stop], cost: float, used_cats: set[str]):
        nonlocal best, count
        if itin:
            count += 1
            ev = evaluate(D, itin, alpha, lam)
            if ev.objective > best[1].objective:
                best = (list(itin), ev)
        if len(itin) == max_stops:
            return
        s = len(itin)
        for v in range(V):
            if D.category[v] in used_cats or cost + D.price[v] > min_budget + 1e-9:
                continue
            if s == 0:
                earliest = 0
            else:
                u, t = itin[-1]
                depart = t + D.dur[u]
                earliest = depart + D.d[depart, u, v]
            for t_v in D.admissible_at_stop(s, v):
                if t_v < earliest:
                    continue
                itin.append((v, t_v))
                extend(itin, cost + D.price[v], used_cats | {D.category[v]})
                itin.pop()

    extend([], 0.0, set())
    return best[0], best[1], count


def describe(D: Discretized, itinerary: list[Stop], names: list[str] | None = None,
             horizon_start: str = "18:00") -> str:
    lines = []
    for s, (v, t) in enumerate(itinerary):
        label = names[v] if names else f"venue {v}"
        end = D.slot_clock(t + D.dur[v], horizon_start)
        lines.append(f"  {s + 1}. {D.slot_clock(t, horizon_start)}-{end}  {label} ({D.category[v]})")
    return "\n".join(lines)
