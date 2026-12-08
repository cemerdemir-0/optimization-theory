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
(real Antalya data: `data/processed/venues.csv` + the OSM road graph, downloaded once to `data/raw/`):

```bash
python -m experiments.run_all          # all experiments E1-E7 (about 3 h on an Apple M2; resumable)
python -m experiments.run_all --plot   # only redraw figures/summaries from the committed CSVs
python -m experiments.e3_fairness      # one experiment; add --quick for a smoke test, --plot to redraw
```

| Script | Question | Outputs |
|---|---|---|
| `e1_scalability` | Where does the exact MILP stop being practical? big-M vs flow | `e1_scalability.csv`, `e1_formulation_table.csv`, `e1_{venues,stops,members}.pdf` |
| `e2_optimality_gap` | How close are greedy and SA to the optimum; SA iteration budget | `e2_*.csv`, `e2_runtime_vs_gap.pdf` |
| `e3_fairness` | Price of fairness over lambda | `e3_*.csv`, `e3_pareto.pdf` |
| `e4_context` | Effect of weather and traffic | `e4_*.csv`, `e4_context.pdf` |
| `e5_sensitivity` | LP shadow price of the budget vs the real MILP change | `e5_*.csv`, `e5_budget.pdf` |
| `e6_group_types` | Harmonious / conflicting / random groups, |K| = 4, 8 | `e6_*.csv`, `e6_group_types.pdf` |
| `e7_time_resolution` | Slot length 5/10/15/30 min | `e7_*.csv`, `e7_resolution.pdf` |
| `example_plan` | Example plan on the map, clear vs. evening rain | `example_plan.csv`, `example_plan.pdf` |
| `graphical_abstract` | Graphical abstract (problem, model, results) | `graphical_abstract.{pdf,png}` |

Outputs go to `results/` (CSV) and `figures/` (PDF); hardware and versions in `results/environment.txt`.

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
