# Decision Log

Decisions taken so far and **why**. Read this before proposing to change the topic, model, tools or workflow.
Add new decisions at the bottom (date, decision, reason, who). Do not delete old ones; if a decision is reversed,
add a new entry that says so.

## Topic and framing

**D1 · 2026-12-02 · Topic: context-aware group activity itinerary planning** (Cem)
A group of friends plans an evening; preferences, budget, weather, traffic and distance matter.
*Why:* original and motivating; covers most of the syllabus (integer programming, LP relaxation/duality, graph
algorithms, metaheuristics); good live demo. Alternatives considered and dropped: edge-computing task offloading
(stronger KKT story, but less motivating), VM placement (safe, less original), SDN traffic engineering (overlaps
with the week-13 lab).

**D2 · 2026-12-02 · Present it as a computer engineering problem, no application** (Cem)
The brief requires "a computer engineering problem". Framing: group recommender / decision-support system, graph
algorithms on a road network, NP-hardness and the exact-vs-heuristic runtime/quality trade-off.
We do **not** build a mobile or web app (Cem explicitly does not want one); code is Python + notebooks.
No user survey: preferences are synthetic, robustness is tested over group types instead.

**D3 · 2026-12-02 · Multi-stop itinerary, not a single venue** (Cem + Claude)
With one venue the problem is a ranking of |V|·|T| ≈ 5 000 (venue, time) options, solved by enumeration in
milliseconds; the instructor would call that trivial. With S ≥ 2 stops the choices are coupled (location, time,
weather, shared budget, fairness over the whole evening) and the search space explodes. The S = 1 case is kept as
a **baseline** (experiment E1) to motivate optimization. After the first stop the group travels **together**;
only home → first and last → home are individual.

## Model

**D4 · 2026-12-02 · Time-indexed MILP, slots of Δ = 15 min, horizon 18:00–24:00** (Claude, accepted by Cem)
Time indexing makes weather, opening hours and time-dependent traffic easy: inadmissible (venue, start slot)
pairs are simply not created. Δ is a parameter; experiment E7 studies 5/10/15/30 min.

**D5 · 2026-12-02 · Objective: λ·mean utility + (1−λ)·min utility** (Claude, accepted by Cem)
λ = 1 utilitarian, λ = 0 least misery. Utility = venue enjoyment − α·travel − β·idle. Home travel differs per
member, so fairness also covers "who has to travel far".

**D6 · 2026-12-02 · Traffic = time-of-day congestion profile** (Cem asked for traffic)
Rush hour 18:00–19:30 ×1.5, 19:30–21:00 ×1.2, later ×1.0, storm ×1.2. Real-time traffic APIs are paid; the
profile is standard in time-dependent routing and is reported as a limitation. FIFO is enforced ("you may wait").
The first stop can only start when **every** member can arrive.

**D7 · 2026-12-02 · Idle-time penalty β = 0.25 and outdoor venues close at 22:00** (Cem)
Without them the optimum contained unrealistic plans (beach at midnight, 30-min idle gaps). Both keep the model
linear; β ≤ α is required for the linearization.

**D8 · 2026-12-02 · Flow formulation is the default; big-M kept for comparison** (Claude, accepted by Cem)
Both give the same integer optimum (verified against brute force), but the flow formulation has a much tighter LP
relaxation (LP gap ~24 % → ~8 %) and is ~17× faster on 20 venues. The comparison is a paper result
(formulation strength, week-12 topic).

## Tools and workflow

**D9 · 2026-12-02 · PuLP pinned to 2.9.0 (bundled CBC), HiGHS as backup** (Claude)
PuLP ≥ 3 no longer ships CBC and 4.x changed the variable API. The course labs use PuLP/CBC.

**D10 · 2026-12-02 · Synthetic venues until OSM data is ready** (Cem + Claude)
Travel times = straight line × 1.3 at 30 km/h + 3 min. The OSM pipeline (Nisa, `feature/osm-data`) only has to
replace the venue list and the two travel-time matrices; the rest of the code stays the same.

**D11 · 2026-12-02 · Git: small changes straight to `main`, big work on branches** (Cem)
Commit per finished feature/file/meaningful step, not one giant commit and not every line.
`gh` CLI is not installed on Cem's machine, so branches have been merged locally with `--no-ff`.

## Presentation

**D12 · 2026-12-03 · Map visualization and live simulation in a Jupyter notebook** (Cem)
The live demo shows results on an interactive map instead of raw Python output: `folium` (Leaflet map on
OpenStreetMap tiles) for homes, venues and the route; `ipywidgets` controls (weather, λ, budget, number of stops)
that re-solve the MILP and redraw the map; folium's `TimestampedGeoJson` plugin to play the evening 18:00 → 24:00;
matplotlib for per-member utility bars. Optional: "what if the forecast is wrong" (rain starts earlier → does the
plan break, what does re-planning gain).
*Why:* makes the model's behaviour visible (rain moves outdoor stops, λ shifts to fairer plans); the same maps
serve as paper figures and the graphical abstract. It stays a **notebook, not an app** (consistent with D2):
Streamlit/Flask were rejected for that reason, Google Maps because it needs a paid API key.
*When:* after heuristics and experiments (Phase 5, 7 Dec): results first, presentation second. Demo uses small
instances (< 2 s) with pre-computed/pre-rendered fallbacks for large instances or no internet.
`ipywidgets` is added to `requirements.txt` at that time.

## Heuristics

**D13 · 2026-12-07 · Greedy uses the "utility per consumed slot" rule, also for the first stop** (Nisa + Claude)
Greedy appends the feasible stop with the best objective gain per extra slot of evening used; the first stop is
scored as objective / end slot. Picking the best single stop first ("gain" rule) is myopic: it often chooses a
late venue (e.g. bowling 21:00-22:30) that leaves no room for more stops. On 9 conflicting-group instances
(|V| = 10-30, S = 3) the mean gap to the MILP optimum was ~23 % for "ratio" vs ~51 % for "gain". Both rules
are kept (`rule=` argument); "ratio" is the default baseline, "gain" with S = 1 equals the enumeration baseline.
Later stops start at the earliest admissible slot after arrival (waiting longer only adds idle time).
Note: the generator's group types are `harmonious`, `conflicting`, `random` ("large" in PHASES E6 means many members).

**D14 · 2026-12-07 · SA encoding: (venue, waiting index) genes; infeasible neighbors are rejected** (Nisa + Claude)
A solution is a sequence of genes (v, k): stop 1 starts at the k-th admissible slot of v, every later stop at the
k-th admissible slot at or after the group's arrival. Time feasibility (opening hours, weather, arrival, traffic)
therefore holds by construction, and every feasible itinerary has exactly one encoding (SA can reach the optimum).
Moves: add, remove, replace, swap, shift k. Budget / category / duplicate violations are **rejected** instead of
penalized: they are cheap to check and a penalty weight would be one more parameter to tune. Start = greedy
solution; geometric cooling 2.0 → 0.01 over 20 000 iterations; best solution seen is returned; seeded.
Preliminary check: optimum found in 45/45 runs (|V| = 10–30, 5 seeds each) and on |V| = 50, 100 (MILP 4–30 s,
SA ~0.3 s). Experiments E1/E2 must confirm this on more instances and larger S before it goes into the paper.
*Update (same day):* a randomized check on 150 tiny instances (random weather, traffic, group type, λ, α, β, S)
against brute force found no infeasible or wrong result, but SA missed the optimum in 4/150 (5 000 iterations):
always cases whose optimal **first stop starts late**, which local ±k shifts reach slowly. Fix: 30 % of first-stop
shifts jump to a uniformly random start slot. Misses dropped to 2/150 (5 000 it.) and the hardest case went from
7/10 to 10/10 seeds at the default 20 000 iterations; large-instance results unchanged. So SA is *not* exact:
the paper must report its hit rate/gap, not claim optimality.

## Visualization

**D15 · 2026-12-07 · Plotting: folium for the demo, matplotlib for the paper, OpenStreetMap tiles** (Nisa + Claude)
`src/plotting.py` has `route_map` (interactive folium map: homes, candidate venues indoor blue / outdoor green,
numbered stops with times and weather, red shared route, dashed personal home legs), `plot_route` (same picture in
matplotlib, vector PDF for the paper, no tile download) and `plot_utilities` (U_k per member with min and mean).
Functions only return figure objects; experiments save them. Default tiles are OpenStreetMap: CartoDB tiles now
require an API key. Legs are straight lines until `src/network.py` exists; real road geometry can then be passed via
`paths=` without changing callers.

## Real data

**D16 · 2026-12-08 · OSM venues and road network: what is real, what is filled in, speed calibration** (Nisa + Claude)
*Venues* (`src/osm_venues.py` → `data/processed/venues.csv`, committed so experiments need no network): 861 named
OSM objects (340 restaurants, 340 cafes, 51 bars/pubs, 7 cinemas, 118 parks, 5 beaches). Unnamed objects dropped;
same name + category within 100 m merged (node + building duplicates); chains with several branches are kept.
The venue box is the study box extended south to 36.84 (the synthetic box cuts the coastline at 36.86 and left
only 2 beaches); synthetic homes keep the original box, so Cem's generator output is byte-identical.
**No bowling alley** is mapped in OSM anywhere in the Antalya area, so the category is absent with real data
(limitation, not a bug). OSM has no price, rating or visit duration: these come from the same category defaults
as the synthetic generator. `opening_hours` exists for only 168/861 (≈ 20 %) venues and is stored but not parsed;
category default hours are used (limitation).
*Road network* (`src/network.py`): OSM drive graph (19 332 nodes, 53 011 edges, largest strongly connected
component), venues/homes snapped to the nearest node, Dijkstra (scipy) on edge travel time. Venue → venue times are
directed; home ↔ venue is the mean of both directions (the model has one h_kv). Measured on 60 random venues:
detour ratio road/straight-line distance median **1.26** (confirms the 1.3 of D10), but speed-limit based times
imply a median **57 km/h**, unrealistic for evening city driving. All road times are therefore scaled by
`ROAD_TIME_FACTOR = 1.9` so the median speed matches the 30 km/h of D10 (road types keep their relative speeds; the
traffic profile still applies on top). After calibration road/straight-line time ratio median is 1.03.
*Why:* keeps all results comparable with the synthetic setting while adding real geography (coast, one-way
streets, arterials). The factor is a calibration assumption, reported as a limitation (no real traffic data).
Overpass `/status` is often down even when queries work, so osmnx's rate-limit check is disabled.

## Experiments

**D17 · 2026-12-08 · Experiment protocol (E1-E7)** (Nisa + Claude)
*Default setting:* real OSM venues + road times (D16), conflicting group, evening rain, rush hour, |V| = 30, |K| = 4,
S = 3, alpha = 0.5, beta = 0.25, lambda = 0.5, MILP = flow formulation with CBC, **300 s time limit** (runs that hit it
are reported as "not proven optimal", never as optimal; CBC overshoots the limit by up to ~85 s). Every method's
objective is recomputed with `src.solution.evaluate`, so all methods are compared on one scale. 5 seeds for E1 and E7,
10 for the others. Runs are sequential with nothing else running, so runtimes are comparable (Apple M2, see
`results/environment.txt`). Scripts are resumable; `EXP_OUT=<dir>` redirects outputs for smoke tests.
*E7 units:* alpha and beta are penalties per slot, so a 5-min slot would triple the penalty of the same trip. E7
scales both by Delta/15 (same penalty per minute), and re-scores every plan at 5-min resolution.
*E5 scope:* only the per-person budget constraint is analysed (sweep of the poorest member's budget, 150-1000 TL).
The time horizon is not a single constraint with a dual in the time-indexed model (it is encoded in the admissible
slots), so its shadow price is not reported. The LP dual sign was checked by finite differences (8/9 exact, the
ninth at a breakpoint).
*CBC early stops:* twice (E6 smoke test, E7 Delta = 5) CBC returned "Solution Found" (feasible, not proven optimal)
after 1-20 s, far below the time limit; solving the same model again gave the proven optimum. It was not
reproducible (also not by running in parallel). `run_method` therefore re-solves once when a MILP stops
non-optimally before 90 % of the time limit and records `retried=True`. In the final results every MILP run below
the limit is proven optimal (1 retried row, E7).
*Why:* honest runtime comparison and a single objective scale are needed for the runtime-vs-quality argument.

