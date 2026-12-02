# Mathematical Model

> **Status: draft, to be completed in Phase 1** (branch `docs/model-formulation`).
> This file is the single source of truth for the formulation; code in `src/model_milp.py` must match it.

## Problem class

Integer linear program (MILP), variant of the Team Orienteering Problem with Time Windows (TOPTW): NP-hard.

## Outline (to be formalized)

- **Sets:** group members `K`, venues `V` (category, indoor/outdoor, price, opening hours, visit duration),
  time slots `T` (e.g. hourly, 18:00–24:00), categories `C`.
- **Parameters:** preference `p[k,v]`, travel times `d[u,v]` (Dijkstra on the road graph) and from each member's
  home, budget `B[k]`, weather `rain[t]`, opening `open[v,t]`, max number of stops `S`.
- **Decision variables:** `x[v,t] ∈ {0,1}` visit venue `v` in slot `t`; transition variables between consecutive
  stops for travel time; auxiliary `η` for the max-min fairness objective.
- **Objective:** `max  λ · (1/|K|) Σ_k U_k + (1-λ) · η − μ · travel`,  with `U_k = Σ_{v,t} p[k,v] x[v,t]` and `η ≤ U_k ∀k`.
- **Constraints:** at most one venue per slot, each venue at most once, at most one venue per category (optional),
  opening hours, weather (`x[v,t] = 0` if `v` is outdoor and `rain[t]`), per-member budget, total time budget,
  travel-time feasibility between consecutive stops.
