"""Heuristic solvers for the group itinerary problem (docs/model.md, section 10).

All heuristics return an itinerary (list of (venue, start slot)) and are scored with the reference
evaluator :func:`src.solution.evaluate`, so their objective values are directly comparable with the
MILP.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from src.instance import Discretized
from src.solution import Evaluation, Stop, evaluate


@dataclass
class HeuristicResult:
    itinerary: list[Stop]
    evaluation: Evaluation
    runtime_s: float

    @property
    def objective(self) -> float:
        return self.evaluation.objective


def _candidates(D: Discretized, itinerary: list[Stop], min_budget: float) -> list[Stop]:
    """All stops that can be appended to ``itinerary`` without breaking a hard constraint.

    First stop: every admissible (venue, slot) pair. Later stops: for each venue only the earliest
    admissible start slot at or after the group's arrival; starting later would only add idle time.
    """
    used = {v for v, _ in itinerary}
    used_cats = {D.category[v] for v in used}
    cost = sum(D.price[v] for v in used)
    s = len(itinerary)

    out: list[Stop] = []
    for v in range(len(D.category)):
        if v in used or D.category[v] in used_cats or cost + D.price[v] > min_budget + 1e-9:
            continue
        slots = D.admissible_at_stop(s, v)
        if s == 0:
            out.extend((v, t) for t in slots)
            continue
        u, t_u = itinerary[-1]
        depart = t_u + D.dur[u]
        arrive = depart + D.d[depart, u, v]
        start = next((t for t in slots if t >= arrive), None)
        if start is not None:
            out.append((v, start))
    return out


def greedy(D: Discretized, S: int = 3, alpha: float = 0.5, lam: float = 0.5, beta: float = 0.25,
           rule: str = "ratio") -> HeuristicResult:
    """Constructive greedy heuristic (baseline).

    Builds the itinerary stop by stop. At each step every feasible extension is scored with the
    exact objective and the best one is appended; the search stops when no extension improves the
    objective or S stops are reached. Choices are never revised, so the result is feasible but in
    general not optimal.

    rule:
      "ratio" - maximize objective gain per extra slot of evening used (end of the new last visit
                minus end of the current one; for the first stop, its end slot), i.e. "utility
                per added time" (default).
      "gain"  - maximize the objective gain itself. The first stop is then the best single-stop
                itinerary, so for S = 1 greedy equals the enumeration baseline (docs/model.md, 9).

    Runtime: O(S * |V| * |T|) evaluations, each O(S * |K|).
    """
    if rule not in ("ratio", "gain"):
        raise ValueError(f"unknown rule {rule!r}")
    start_time = time.perf_counter()
    min_budget = float(D.budget.min())

    itinerary: list[Stop] = []
    current = Evaluation(False)
    while len(itinerary) < S:
        best_score, best_stop, best_eval = None, None, None
        for stop in _candidates(D, itinerary, min_budget):
            ev = evaluate(D, itinerary + [stop], alpha, lam, beta=beta)
            if not ev.feasible:
                continue
            if not itinerary:
                v, t_v = stop
                # ratio: utility per slot of the evening consumed, so an early first stop that
                # leaves room for later stops is preferred over a late one that ends the evening
                score = ev.objective if rule == "gain" else ev.objective / (t_v + D.dur[v])
            else:
                gain = ev.objective - current.objective
                if gain <= 1e-9:
                    continue
                if rule == "gain":
                    score = gain
                else:
                    u, t_u = itinerary[-1]
                    v, t_v = stop
                    extra = (t_v + D.dur[v]) - (t_u + D.dur[u])
                    score = gain / extra
            if best_score is None or score > best_score:
                best_score, best_stop, best_eval = score, stop, ev
        if best_stop is None:
            break
        itinerary.append(best_stop)
        current = best_eval

    return HeuristicResult(itinerary, current, time.perf_counter() - start_time)
