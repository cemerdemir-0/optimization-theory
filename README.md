# Context-Aware Group Activity Itinerary Planning on Urban Road Networks

**CSE 413 – Optimization Theory and Applications · Akdeniz University · Fall 2026–2027**

> Team project (Cem, Nisa). New here? Read this file, then [`PHASES.md`](PHASES.md) (status, what to do and when),
> [`docs/decisions.md`](docs/decisions.md) (why things are the way they are) and
> [`CONTRIBUTING.md`](CONTRIBUTING.md) (how we use Git).

## Problem

A group of friends wants to plan an evening together: e.g. **dinner → activity → café**.
Every member has different preferences, a personal money budget and lives in a different part of the city.
The plan must respect venue opening hours, the available time, and the **weather forecast**: outdoor venues are not
allowed in hours with rain or storm.

We formulate this as an **integer program**: choose which venues to visit, in which order and in which time slot, to
maximize the group's utility while keeping the plan **fair** (no member should be very unhappy) and travel short.
The problem is a variant of the **Team Orienteering Problem with Time Windows** and is **NP-hard**.

From a computer engineering point of view the project studies:

- **Group recommendation** as constrained optimization (average vs. least-misery aggregation),
- **Graph algorithms** on a real road network (OpenStreetMap, Antalya) for travel times,
- **Exact vs. heuristic algorithms**: branch-and-bound MILP versus greedy and simulated annealing, with
  runtime / optimality-gap / scalability analysis,
- **Sensitivity analysis** of time and budget constraints via the LP relaxation.

## Methods

| Method | Purpose |
|---|---|
| MILP (PuLP + CBC, branch and bound) | Exact optimum on small and medium instances |
| LP relaxation | Upper bound, optimality gap, dual values (shadow prices) |
| Greedy heuristic | Baseline |
| Simulated Annealing | Scalable approximate solver |
| Dijkstra on the road graph | Travel-time matrix between homes and venues |

Full mathematical model: [`docs/model.md`](docs/model.md).

## Setup

```bash
git clone https://github.com/cemerdemir-0/optimization-theory.git
cd optimization-theory
python -m venv .venv
# Windows:     .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Python 3.11 or newer.

## Reproducing the results

Every figure and table in the paper is produced by a script in `experiments/`
(commands are filled in as experiments are added):

```bash
python -m experiments.<experiment_name> --seed 42
```

Outputs go to `results/` (CSV) and `figures/` (PDF/PNG).

## Repository layout

```
data/          raw and processed data (venues, travel times, synthetic groups)
src/           optimization models, heuristics, road-network utilities
experiments/   one script per paper experiment
notebooks/     live demo for the presentation
figures/       figures used in the paper
results/       experiment outputs
paper/         IEEE LaTeX source
docs/          model formulation, AI usage log
```

## Deliverables

- [ ] IEEE paper (≤ 10 pages) – `paper/`
- [ ] Reproducible code – `src/`, `experiments/`
- [ ] Graphical abstract – `figures/`
- [ ] Presentation + live demo – `notebooks/demo.ipynb` (interactive map: change weather, fairness weight or
      budget, re-solve, and watch the route change; time simulation of the evening)

## AI usage

AI tools were used during this project; every use is logged in [`docs/ai_usage.md`](docs/ai_usage.md) and summarized
in the paper, as required by the course policy.
