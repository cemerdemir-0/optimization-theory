"""Heuristic solvers for the group itinerary problem (docs/model.md, section 10).

All heuristics return an itinerary (list of (venue, start slot)) and are scored with the reference
evaluator :func:`src.solution.evaluate`, so their objective values are directly comparable with the
MILP.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

import numpy as np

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


# ----------------------------------------------------------------------------- simulated annealing
# A solution is encoded as a list of genes (venue, k). The start slot of every stop is decoded
# from the genes: stop 1 starts at the k-th admissible start slot of its venue, every later stop at
# the k-th admissible start slot at or after the group's arrival (k = 0: no extra waiting). Every
# feasible itinerary has exactly one encoding, so SA can in principle reach the MILP optimum, and
# time feasibility (opening hours, weather, arrival, traffic) holds by construction.

Gene = tuple[int, int]


def _decode(D: Discretized, genes: list[Gene]) -> list[Stop] | None:
    """Genes -> itinerary, or None if some stop has no admissible start slot left."""
    itinerary: list[Stop] = []
    for s, (v, k) in enumerate(genes):
        slots = D.admissible_at_stop(s, v)
        if s > 0:
            u, t_u = itinerary[-1]
            depart = t_u + D.dur[u]
            arrive = depart + D.d[depart, u, v]
            slots = [t for t in slots if t >= arrive]
        if k >= len(slots):
            return None
        itinerary.append((v, slots[k]))
    return itinerary


def _encode(D: Discretized, itinerary: list[Stop]) -> list[Gene]:
    """Itinerary -> genes (inverse of :func:`_decode` for a time-feasible itinerary)."""
    genes: list[Gene] = []
    for s, (v, t) in enumerate(itinerary):
        slots = D.admissible_at_stop(s, v)
        if s > 0:
            u, t_u = itinerary[s - 1]
            depart = t_u + D.dur[u]
            arrive = depart + D.d[depart, u, v]
            slots = [x for x in slots if x >= arrive]
        genes.append((v, slots.index(t)))
    return genes


FIRST_STOP_JUMP_PROB = 0.3  # share of first-stop shifts that jump to a uniformly random start slot


def _neighbor(D: Discretized, genes: list[Gene], S: int, rng: np.random.Generator) -> list[Gene]:
    """One random move: add, remove, replace, swap or shift (change the waiting index k)."""
    V = len(D.category)
    g = list(genes)
    used = {v for v, _ in g}
    moves = ["replace", "shift"]
    if len(g) < S and len(used) < V:
        moves.append("add")
    if len(g) > 1:
        moves += ["remove", "swap"]
    move = moves[rng.integers(len(moves))]

    if move == "add":
        v = int(rng.choice([x for x in range(V) if x not in used]))
        g.insert(int(rng.integers(len(g) + 1)), (v, 0))
    elif move == "remove":
        del g[int(rng.integers(len(g)))]
    elif move == "replace":
        free = [x for x in range(V) if x not in used]
        if free:
            i = int(rng.integers(len(g)))
            g[i] = (int(rng.choice(free)), 0)
    elif move == "swap":
        i, j = rng.choice(len(g), size=2, replace=False)
        g[i], g[j] = (g[j][0], 0), (g[i][0], 0)
    else:  # shift: start earlier/later
        i = int(rng.integers(len(g)))
        v, k = g[i]
        n_first = len(D.admissible_at_stop(0, v)) if i == 0 else 0
        if i == 0 and n_first and rng.random() < FIRST_STOP_JUMP_PROB:
            # the first stop's index spans the whole evening; local steps alone reach a late
            # optimal start only slowly, so sometimes jump anywhere
            g[i] = (v, int(rng.integers(n_first)))
        else:
            step = int(rng.integers(1, 5)) if i == 0 else 1
            g[i] = (v, max(0, k + step * (1 if rng.random() < 0.5 else -1)))
    return g


def simulated_annealing(D: Discretized, S: int = 3, alpha: float = 0.5, lam: float = 0.5,
                        beta: float = 0.25, n_iter: int = 20000, temp_start: float = 2.0,
                        temp_end: float = 0.01, seed: int = 0, time_limit: float | None = None,
                        initial: list[Stop] | None = None) -> HeuristicResult:
    """Simulated annealing over itineraries (docs/model.md, section 10).

    Starts from the greedy itinerary (or ``initial``), proposes one random move per iteration
    (add / remove / replace a stop, swap two stops, shift a start time) and accepts a worse
    neighbor with probability exp(delta / T). The temperature falls geometrically from
    ``temp_start`` to ``temp_end`` over ``n_iter`` iterations. Infeasible neighbors (budget,
    repeated category or venue, no admissible start slot) are rejected, so the current solution is
    always feasible. Returns the best itinerary seen. Deterministic for a fixed ``seed``.

    Runtime: O(n_iter * S * (|T| + |K|)); independent of the number of MILP variables.
    """
    start_time = time.perf_counter()
    rng = np.random.default_rng(seed)

    if initial is None:
        initial = greedy(D, S, alpha, lam, beta).itinerary
    genes = _encode(D, initial)
    cur = evaluate(D, initial, alpha, lam, S, beta=beta)
    if not cur.feasible:
        raise ValueError(f"initial itinerary is infeasible: {cur.violations}")
    best_itin, best = list(initial), cur

    cooling = (temp_end / temp_start) ** (1.0 / max(1, n_iter - 1))
    temp = temp_start
    for _ in range(n_iter):
        if time_limit is not None and time.perf_counter() - start_time > time_limit:
            break
        cand_genes = _neighbor(D, genes, S, rng)
        temp *= cooling
        itin = _decode(D, cand_genes)
        if itin is None:
            continue
        ev = evaluate(D, itin, alpha, lam, S, beta=beta)
        if not ev.feasible:
            continue
        delta = ev.objective - cur.objective
        if delta >= 0 or rng.random() < math.exp(delta / temp):
            genes, cur = cand_genes, ev
            if cur.objective > best.objective + 1e-12:
                best_itin, best = itin, ev
    return HeuristicResult(best_itin, best, time.perf_counter() - start_time)
