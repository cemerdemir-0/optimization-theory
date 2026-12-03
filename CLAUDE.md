# CLAUDE.md

Guidance for Claude (and any AI assistant) working in this repository.

## Start and end of every session (mandatory)

Two people (Cem and Nisa) work on this repo, each with their own AI assistant, and the assistants do not share memory.
The repository is the only shared memory, so:

**At the start of a session**
1. `git pull` on `main`.
2. Read the **"Son durum"** block at the top of `PHASES.md` (what is done, what is next, who does what).
3. Read `docs/decisions.md` before proposing changes to the problem, the model, tools or workflow. Do **not**
   reopen a decision recorded there unless the user explicitly asks; if new facts contradict one, say so.
4. Read `docs/model.md` before touching `src/model_milp.py`, `src/solution.py` or anything that changes the model.
5. Ask the user who they are (Cem = **A**, Nisa = **B**) if it is not clear, then pick up their open tasks.

**At the end of a session** (or after a major step)
1. Tick finished tasks in `PHASES.md` and rewrite its **"Son durum"** block (date, done, next, open issues).
2. Append any new decision (what + why) to `docs/decisions.md`.
3. Append AI usage to `docs/ai_usage.md`.
4. Run `python -m pytest -q`, commit and push, so the other person's assistant sees the same state.

## Project in one paragraph

Term project for **CSE 413 Optimization Theory and Applications** (Akdeniz University, Computer Engineering, Fall 2026).
We model **context-aware group activity itinerary planning** as an optimization problem: a group of friends with
different preferences must choose a multi-stop evening itinerary (e.g. dinner → activity → café) over real venues
on a real urban road network (Antalya, OpenStreetMap), subject to opening hours, a time budget, a per-person money
budget, **hourly weather** (outdoor venues are infeasible in rainy slots) and **time-dependent traffic**. The
objective trades off group utility, **fairness** (max-min utility, "least misery"), travel and idle time. The
problem is a variant of the **(Time-Dependent) Orienteering Problem with Time Windows** → MILP, NP-hard.

Deadline: **2026-12-13**. Phases and dates: see `PHASES.md`.

## Deliverables (from the course brief)

1. Paper in **IEEE format, max 10 pages** (`paper/`), sections: Abstract + Index Terms, Introduction, Related Work,
   Problem Formulation (variables, objective, constraints, **problem class**), Method, Experimental Setup, Results
   and Discussion, Conclusion and Limitations, References.
2. Code that reproduces **every** figure and table in the paper (`src/`, `experiments/`).
3. A graphical abstract (`figures/graphical_abstract.*`).
4. Final presentation: 15 min + **live demo** (`notebooks/demo.ipynb`): interactive folium map with ipywidgets
   controls (weather, λ, budget, stops) that re-solve and redraw, plus a time simulation of the evening.
   Planned for Phase 5, after heuristics and experiments; still a notebook, not an app (`docs/decisions.md` D12).

Grading focus: **model** the problem, **choose a method that fits its structure**, **implement** it,
**judge the result critically**. Learning outcome 3 also asks for duality/KKT-based certification and sensitivity
analysis → we use the LP relaxation (bounds, duals/shadow prices) and state clearly where that is only an approximation
for the integer problem.

## Framing: this is a computer engineering problem

Always present the work as an engineering / algorithmic problem, never as a tourism or "app" project:

- **Recommender / decision-support systems:** group recommendation (aggregation strategies: average, least misery).
- **Graph algorithms:** travel times from shortest paths (Dijkstra) on a real road graph.
- **Computational complexity:** NP-hard; exact MILP time grows exponentially with instance size, heuristics are
  polynomial. A central experiment is the **runtime vs. solution-quality trade-off** under a computational budget.
- We do **not** build a mobile/web application. Code is Python scripts + notebooks only.

## Methods

| Method | Role | Where |
|---|---|---|
| MILP with PuLP 2.9 + CBC (branch and bound); `formulation="flow"` (default) or `"bigM"` | Exact solution, ground truth on small/medium instances | `src/model_milp.py` |
| LP relaxation (`relax=True`) | Upper bound, optimality gap, dual values for sensitivity | `src/model_milp.py` |
| Evaluator + brute force | Reference objective/constraint check; exact solver for tiny instances | `src/solution.py` |
| Synthetic instances | Venues, groups, weather, traffic until OSM data exists | `src/generator.py`, `src/instance.py` |
| Greedy constructive heuristic | Baseline | `src/heuristics.py` |
| Simulated Annealing (optionally GA) | Large instances, compared to MILP | `src/heuristics.py` |
| Dijkstra on OSM road graph | Travel-time matrix | `src/network.py` |

Mathematical formulation (the single source of truth) lives in `docs/model.md`. If code and `docs/model.md`
disagree, fix one of them in the same commit.

## Repository layout

```
data/raw/          raw downloads (OSM extracts); large files are git-ignored
data/processed/    cleaned venue table, travel-time matrices, synthetic groups
src/               library code (no plotting side effects, no hard-coded paths)
experiments/       one script per experiment -> writes to results/ and figures/
notebooks/         demo.ipynb for the live presentation, exploratory notebooks
figures/           final figures used in the paper (PDF/PNG)
results/           CSV/JSON outputs of experiments
paper/             IEEE LaTeX source
tests/             pytest; MILP is checked against brute force
docs/              model.md (formulation), decisions.md (decision log), ai_usage.md (AI declaration log)
```

## Coding conventions

- Python 3.11+ (team uses 3.13). Dependencies in `requirements.txt`; add new ones there in the same commit.
- Fix random seeds (`numpy.random.default_rng(seed)`); every experiment takes `--seed`.
- Paths via `pathlib.Path`, relative to the repo root. No absolute Windows paths.
- Experiments write results to `results/*.csv` and figures to `figures/*.pdf`; the paper only uses those files.
- Keep `src/` functions pure and testable; plotting lives in `experiments/` or notebooks.
- Type hints and short docstrings on public functions. No large commented-out blocks.

## Git workflow

See `CONTRIBUTING.md`. Summary: be practical — small changes (docs, fixes, config) go straight to `main`;
big work (new model/algorithm, data pipeline, experiments, paper sections) gets its own branch
(`feature/...`, `exp/...`, `paper/...`, `fix/...`, `docs/...`) and a PR. Conventional Commits; commit when a
feature, a file or a meaningful step is done — not one giant commit, not a commit per line.

## AI usage declaration (mandatory)

The syllabus requires declaring AI use in the report; undeclared use counts as plagiarism.
Whenever an AI assistant contributes code, text or ideas, append a line to `docs/ai_usage.md`
(date, who, tool, what for). The paper gets a short "AI Usage Statement" built from that log.

## If the assistant is not Claude Code

Claude Code loads this file automatically. Other assistants (claude.ai chat, ChatGPT, …) do not: paste or upload
`CLAUDE.md`, `PHASES.md`, `docs/decisions.md` and `docs/model.md` at the start of the conversation.

## Communication

The team speaks Turkish; answer in Turkish unless asked otherwise. Code, comments, commit messages and the
paper are in English.
