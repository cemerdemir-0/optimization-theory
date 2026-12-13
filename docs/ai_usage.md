# AI Usage Log

Course policy (CSE 413 syllabus): if AI tools are used in the project, how they were used must be declared in the
report. Undeclared use is treated as plagiarism. Log **every** use here; the paper's "AI Usage Statement" is written
from this file.

| Date | Who | Tool | What it was used for | What we did ourselves |
|---|---|---|---|---|
| 2026-12-02 | Cem | Claude (Claude Code) | Brainstorming the project topic; drafting the repository structure, README, CLAUDE.md, PHASES.md, CONTRIBUTING.md | Chose the topic and scope, reviewed and edited the documents |
| 2026-12-02 | Cem | Claude (Claude Code) | Drafting the MILP formulation in docs/model.md (variables, constraints, linearization, complexity notes) | Defined the problem context (preferences, weather, distance), will verify every constraint by hand and on small instances |
| 2026-12-02 | Cem | Claude (Claude Code) | Extending the model with time-dependent traffic, the S=1 enumeration baseline and new experiments (E1, E4, E7) | Raised the traffic and "everyone must arrive" requirements, questioned whether a single-venue version is too simple |
| 2026-12-02 | Cem | Claude (Claude Code) | Implementing the instance generator (src/instance.py, src/generator.py) and its unit tests | Reviewed scenarios (weather, traffic, group types) and parameter ranges |
| 2026-12-02 | Cem | Claude (Claude Code) | Implementing the evaluator/brute-force verifier (src/solution.py), the MILP in two formulations (big-M and flow) and tests | Checked that MILP and brute force agree; reviewed the big-M vs flow comparison |
| 2026-12-02 | Cem | Claude (Claude Code) | Adding the idle-time penalty (beta) and 22:00 closing for outdoor venues to model, evaluator and MILP | Spotted unrealistic plans (beach at midnight, idle gaps) and decided on both rules |
| 2026-12-07 | Nisa | Claude (Claude Code) | Analysing the repository and course brief into an ordered task list; implementing the greedy heuristic (src/heuristics.py) and its tests | Defined the task order, reviewed the greedy rule choice (ratio vs gain) and the gap results |
| 2026-12-07 | Nisa | Claude (Claude Code) | Implementing simulated annealing (encoding, moves, cooling) and its tests; updating PHASES/decisions | Asked for careful, verified steps; reviewed the SA vs MILP/greedy comparison |
| 2026-12-07 | Nisa | Claude (Claude Code) | Implementing map/route plotting (src/plotting.py) and its tests | Checked the rendered maps (clear vs. rain route) visually |
| 2026-12-08 | Nisa | Claude (Claude Code) | OSM venue pipeline (src/osm_venues.py), road network + Dijkstra travel times (src/network.py), real-data instance builder, offline tests | Chose to wait for the OSM servers instead of a large download; reviewed data quality (missing bowling, beaches) and the speed calibration |
| 2026-12-08 | Nisa | Claude (Claude Code) | Experiment scripts E1-E7 (experiments/), running them, checking results (dual sign, early CBC stops, E7 units), README/PHASES/decisions updates | Approved the experiment plan and the results before committing; decided when to pause and resume the runs |
| 2026-12-08 | Nisa | Claude (Claude Code) | Drafting the IEEE paper (all sections), finding and checking references, example-plan figure, graphical abstract, demo notebook with time simulation | Asked for and reviewed three full fact-check passes of the paper against the results; chose the author names; approved each step before committing |
| 2026-12-10 | Cem | Claude (Claude Code) | Reviewing the paper draft; correcting where the beta <= alpha requirement is justified in Sec. III-F and recompiling the PDF | Read the draft, chose which review findings to apply (only this one) |
| 2026-12-13 | Cem | Claude (Claude Code) | Checking the paper against the course brief; shortening the abstract, removing two development numbers without a script from Sec. IV, fixing Fig. 1 labels and adding a --plot mode to example_plan | Asked for the check and approved applying the fixes |
