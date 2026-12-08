"""Shared helpers for the experiment scripts: instances, solver runs, resumable CSV output.

Default setting (docs/decisions.md D16): real Antalya venues from OSM, road-network travel times,
conflicting group, evening rain, rush-hour traffic. Every run records the objective with the
reference evaluator, so all methods are compared on exactly the same scale.
"""

from __future__ import annotations

import csv
import os
import platform
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

from src.generator import generate_instance, instance_from_venues
from src.heuristics import greedy, simulated_annealing
from src.instance import Discretized, Instance
from src.model_milp import solve_milp
from src.solution import brute_force, evaluate

ROOT = Path(__file__).resolve().parents[1]
# EXP_OUT=<dir> redirects results/ and figures/ (used for smoke tests, keeps the real outputs clean)
_OUT = Path(os.environ["EXP_OUT"]) if os.environ.get("EXP_OUT") else ROOT
RESULTS = _OUT / "results"
FIGURES = _OUT / "figures"
MILP_TIME_LIMIT = 300.0  # seconds; runs that hit it are reported as "time limit", not as optimal


@lru_cache(maxsize=1)
def venue_pool():
    from src.osm_venues import read_venues_csv
    return read_venues_csv(ROOT / "data/processed/venues.csv")


@lru_cache(maxsize=1)
def road_network():
    from src.network import load_network
    return load_network(ROOT / "data/raw/antalya_drive.graphml")


def make_instance(n_venues: int, n_members: int = 4, group_type: str = "conflicting",
                  weather: str = "evening_rain", traffic: str = "rush_hour", seed: int = 0,
                  data: str = "osm") -> Instance:
    """data="osm": real venues + road times (default); data="synthetic": Cem's generator."""
    if data == "synthetic":
        return generate_instance(n_venues, n_members, group_type, weather, traffic, seed)
    from src.network import with_road_times
    inst = instance_from_venues(venue_pool(), n_venues, n_members, group_type, weather, traffic, seed)
    return with_road_times(inst, road_network())


def run_method(method: str, D: Discretized, S: int, lam: float = 0.5, alpha: float = 0.5,
               beta: float = 0.25, seed: int = 0, time_limit: float = MILP_TIME_LIMIT,
               formulation: str = "flow") -> dict:
    """Run one method and return a result row (objective re-checked with the evaluator)."""
    row: dict = dict(method=method, retried=False)
    if method in ("milp", "lp"):
        def solve():
            return solve_milp(D, S=S, lam=lam, alpha=alpha, beta=beta, relax=(method == "lp"),
                              time_limit=time_limit, formulation=formulation)
        res = solve()
        # Once (E6 smoke test, 2026-12-08) CBC returned "Solution Found" after ~1 s, far below the
        # time limit; re-running the same model gave the proven optimum. Not reproducible, so guard
        # against it: an early non-optimal stop is solved again once and flagged in the CSV.
        if method == "milp" and res.status != "Optimal Solution Found" and res.runtime_s < 0.9 * time_limit:
            res, row["retried"] = solve(), True
        row.update(status=res.status, runtime_s=res.runtime_s, n_binary=res.n_binary,
                   n_continuous=res.n_continuous, n_constraints=res.n_constraints)
        if method == "lp":
            row.update(objective=res.objective, feasible="")
            return row
        itinerary = res.itinerary
        row["optimal"] = res.status == "Optimal Solution Found"
    elif method == "greedy":
        res = greedy(D, S, alpha, lam, beta)
        itinerary, row["runtime_s"] = res.itinerary, res.runtime_s
    elif method == "sa":
        res = simulated_annealing(D, S, alpha, lam, beta, seed=seed)
        itinerary, row["runtime_s"] = res.itinerary, res.runtime_s
    elif method == "enum":  # exact for S = 1 (docs/model.md, section 9)
        import time
        t = time.perf_counter()
        itinerary, _, _ = brute_force(D, S, alpha, lam, beta)
        row["runtime_s"] = time.perf_counter() - t
    else:
        raise ValueError(method)
    ev = evaluate(D, itinerary, alpha, lam, S, beta=beta) if itinerary else None
    row.update(objective=ev.objective if ev else None, feasible=bool(ev and ev.feasible),
               n_stops=len(itinerary), itinerary=" ".join(f"{v}@{t}" for v, t in itinerary))
    if ev is not None and ev.utilities is not None:
        row.update(u_mean=float(ev.utilities.mean()), u_min=float(ev.utilities.min()),
                   idle_slots=ev.idle_slots)
    return row


class ResultFile:
    """Append-only CSV; rows whose key columns are already present are skipped (resumable runs)."""

    def __init__(self, name: str, key: list[str]):
        RESULTS.mkdir(parents=True, exist_ok=True)
        self.path = RESULTS / name
        self.key = key
        self.done: set[tuple] = set()
        self.fields: list[str] | None = None
        if self.path.exists():
            with self.path.open(encoding="utf-8") as f:
                reader = csv.DictReader(f)
                self.fields = reader.fieldnames
                self.done = {tuple(str(r[k]) for k in key) for r in reader}

    def has(self, **key) -> bool:
        return tuple(str(key[k]) for k in self.key) in self.done

    def add(self, row: dict) -> None:
        if self.fields is None:
            self.fields = list(row)
            with self.path.open("w", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=self.fields).writeheader()
        with self.path.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=self.fields, extrasaction="ignore").writerow(row)
        self.done.add(tuple(str(row[k]) for k in self.key))


def write_environment() -> None:
    """Hardware/software of this machine -> results/environment.txt (paper: Experimental Setup)."""
    import numpy
    import pulp

    cpu = platform.processor()
    if sys.platform == "darwin":
        try:
            cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                                 text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            pass
    mem = ""
    if sys.platform == "darwin":
        try:
            b = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True,
                                   check=True).stdout)
            mem = f"{b / 2**30:.0f} GB"
        except (OSError, subprocess.CalledProcessError, ValueError):
            pass
    lines = [f"os: {platform.platform()}", f"cpu: {cpu}", f"cores: {os.cpu_count()}", f"memory: {mem}",
             f"python: {platform.python_version()}", f"pulp: {pulp.__version__} (CBC bundled)",
             f"numpy: {numpy.__version__}", f"milp_time_limit_s: {MILP_TIME_LIMIT}"]
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "environment.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
