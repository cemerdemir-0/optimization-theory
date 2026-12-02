# Mathematical Model

> Single source of truth for the formulation. `src/model_milp.py` must implement exactly this model;
> if one changes, update the other in the same commit.

## 1. Informal description

A group of $|K|$ friends plans an evening of at most $S$ consecutive stops (e.g. dinner → bowling → café).
Each member travels **individually** from home to the first stop and from the last stop back home; between stops
the group travels **together**. Each venue has a category, a price, opening hours, a visit duration and an
indoor/outdoor flag. The context of the evening is given by

- the **weather forecast**: outdoor venues are infeasible in rainy or stormy time slots,
- **traffic**: travel times depend on the departure time (rush hour vs. late evening).

We choose **which venues, in which order and at which start times** so that the group is, on average, happy
(efficiency) and no member is very unhappy (fairness), while respecting time and money budgets.

Why multiple stops matter: with $S = 1$ the problem is a ranking of $|V|\cdot|T|$ (venue, start time) options and is
solved by enumeration (§9). With $S \ge 2$ the choices are coupled through location (travel between stops and to
each home), time (duration, opening hours, weather, traffic), the shared money budget, and fairness, which is
measured over the **whole evening** (a member may be compensated at a later stop).

## 2. Sets and indices

| Symbol | Meaning |
|---|---|
| $k \in K$ | group members |
| $v, u \in V$ | candidate venues |
| $c \in C$ | venue categories (restaurant, café, cinema, park, …); $V_c \subseteq V$ venues of category $c$ |
| $s \in \{1,\dots,S\}$ | stop positions in the itinerary |
| $t \in T = \{0,\dots,|T|-1\}$ | time slots of length $\Delta$ (default $\Delta = 15$ min, 18:00–24:00 → $|T| = 24$) |
| $A_{sv} \subseteq T$ | **admissible start slots** of venue $v$ at stop $s$ (precomputed, see §4) |

## 3. Parameters

| Symbol | Meaning | Source |
|---|---|---|
| $p_{kv} \ge 0$ | utility of member $k$ for venue $v$ | $p_{kv} = 10\, r_{k,c(v)}\, q_v$, with category preference $r_{kc}\in[0,1]$ (synthetic) and venue quality $q_v\in[0,1]$ |
| $\delta_v \in \mathbb{Z}_{>0}$ | visit duration of $v$ in slots | category default |
| $\pi_v \ge 0$ | price per person at $v$ | category / OSM tags |
| $B_k$ | money budget of member $k$ | synthetic |
| $o_v \in \{0,1\}$ | 1 if $v$ is outdoor | OSM tags (park, beach, open-air) |
| $w_t \in \{\text{clear},\text{rain},\text{storm}\}$ | weather in slot $t$ | weather scenario |
| $\text{open}_{vt} \in \{0,1\}$ | $v$ is open during slot $t$ | OSM `opening_hours` or category default |
| $d^0_{uv},\ h^0_{kv}$ | free-flow travel time (minutes) venue→venue and home of $k$→venue | Dijkstra on the road graph |
| $\varphi_t \ge 1$ | traffic congestion factor for departures in slot $t$ | traffic profile (§3.1) |
| $d_{uv}(t)$ | travel time $u \to v$ departing in slot $t$, in slots: $\lceil \varphi_t\, d^0_{uv} / \Delta \rceil$ | derived |
| $h_{kv}(t)$ | travel time between home of $k$ and $v$ departing in slot $t$, in slots: $\lceil \varphi_t\, h^0_{kv} / \Delta \rceil$ | derived |
| $\alpha \ge 0$ | utility lost per slot of travel | parameter |
| $\beta \in [0, \alpha]$ | utility lost per slot the group waits idle between stops | parameter |
| $\lambda \in [0,1]$ | efficiency–fairness weight | parameter (swept in E3) |
| $M$ | big-M constant, $M = |T| + \max_v \delta_v + \max_{u,v,t} d_{uv}(t)$ | derived |

### 3.1 Traffic model

Real-time traffic data (e.g. commercial routing APIs) is not freely available, so we use a **time-of-day congestion
profile**, a standard simplification in time-dependent routing:

| Departure time | $\varphi_t$ (default) |
|---|---|
| 18:00–19:30 (evening rush hour) | 1.5 |
| 19:30–21:00 | 1.2 |
| 21:00–24:00 | 1.0 |

Storm slots additionally multiply $\varphi_t$ by 1.2 (slower driving). We assume the **FIFO property**
(leaving later never means arriving earlier), which holds for this profile as long as consecutive factors do not
drop too sharply; the instance generator checks it. Using a real traffic source is listed as a limitation.

## 4. Preprocessing: admissible start slots (weather, opening hours, traffic)

A visit of $v$ starting at $t$ occupies slots $t,\dots,t+\delta_v-1$. A start slot is admissible if

$$
A_v = \Big\{ t \in T \;:\; t+\delta_v \le |T|,\;\; \text{open}_{v\tau}=1 \text{ and } \big(o_v = 0 \lor w_\tau = \text{clear}\big)\;\; \forall \tau \in \{t,\dots,t+\delta_v-1\} \Big\}.
$$

For the **first stop** every member must also be able to arrive in time. Members can leave home at 18:00 ($t=0$)
at the earliest; by FIFO the earliest arrival of $k$ at $v$ is $h_{kv}(0)$, so

$$
A_{1v} = \big\{ t \in A_v \;:\; t \ge E_v \big\}, \qquad E_v = \max_{k \in K} h_{kv}(0), \qquad A_{sv} = A_v \ (s \ge 2).
$$

Weather, opening hours and "everyone can make it" are therefore **hard constraints enforced by variable
elimination**: variables $x_{svt}$ with $t \notin A_{sv}$ are never created. This keeps the model small and the LP
relaxation tighter.

## 5. Decision variables

| Variable | Domain | Meaning |
|---|---|---|
| $x_{svt}$ | $\{0,1\}$, $t \in A_{sv}$ | stop $s$ is venue $v$ starting in slot $t$ |
| $y_{sv}$ | expression | stop $s$ is venue $v$: $y_{sv} = \sum_{t\in A_{sv}} x_{svt}$ |
| $a_s$ | expression | stop $s$ is used: $a_s = \sum_v y_{sv}$ |
| $\tau_s$ | expression | start slot of stop $s$: $\tau_s = \sum_{v,t} t\, x_{svt}$ |
| $z_{sutv}$ | $[0,1]$, $s<S$ | stop $s$ is $u$ starting at $t$ **and** stop $s{+}1$ is $v$ (travel arc; departure slot $t+\delta_u$) |
| $\ell_{svt}$ | $[0,1]$ | stop $s$ is $v$ starting at $t$ **and** it is the last stop (return trip home departs at $t+\delta_v$) |
| $U_k$ | $\mathbb{R}$ | net utility of member $k$ |
| $\eta$ | $\mathbb{R}$ | utility of the least happy member |

Only $x$ is integer; $z,\ell$ are continuous linearizations that are tight at the optimum (remark in §7).
Arcs carry the start slot of $u$ because, with traffic, the travel time depends on the departure time.

## 6. Objective

$$
\max \;\; \lambda \,\frac{1}{|K|}\sum_{k\in K} U_k \;+\; (1-\lambda)\,\eta
$$

- $\lambda = 1$: **utilitarian** (average satisfaction), $\lambda = 0$: **egalitarian / least misery**.

Net utility of a member = enjoyment of the visited venues minus travel burden:

$$
U_k = \sum_{s,v} p_{kv}\, y_{sv} \;-\; \alpha\Big(
\underbrace{\sum_{v,t} h_{kv}(t)\, x_{1vt}}_{\text{home}\to\text{first}}
+ \underbrace{\sum_{s,v,t} h_{kv}(t+\delta_v)\, \ell_{svt}}_{\text{last}\to\text{home}}
+ \underbrace{\sum_{s<S}\sum_{u,t,v} d_{uv}(t+\delta_u)\, z_{sutv}}_{\text{shared legs}}\Big)
\;-\; \beta\, I \qquad \forall k
$$

where the **idle time** of the group (waiting between stops) is linear in the variables:

$$
I = \underbrace{\sum_{s,v,t} (t+\delta_v)\,\ell_{svt}}_{\text{end of last visit}} - \tau_1 - \sum_{s,v}\delta_v\, y_{sv} - \sum_{s<S}\sum_{u,t,v} d_{uv}(t+\delta_u)\, z_{sutv}.
$$

Shared travel therefore enters $U_k$ with weight $-(\alpha-\beta)$; requiring $\beta \le \alpha$ keeps it a cost,
which the linearization of $z$ relies on (remark in §7).

$$
\eta \le U_k \qquad \forall k \in K
$$

For the first leg we approximate the congestion by the factor of the arrival slot $t$ (the member arrives just in
time). Home travel differs per member, so a member living far from the chosen area loses utility: this is what
makes the **fairness** term meaningful beyond preferences.

## 7. Constraints

**Itinerary structure**

$$
\begin{aligned}
&\textstyle\sum_{v}\sum_{t\in A_{sv}} x_{svt} = a_s \le 1 && \forall s && \text{(1) one venue per stop}\\
&a_{s+1} \le a_s && \forall s<S && \text{(2) no gaps: stops are filled in order}\\
&a_1 = 1 && && \text{(3) at least one stop}\\
&\textstyle\sum_{s} y_{sv} \le 1 && \forall v && \text{(4) each venue at most once}\\
&\textstyle\sum_{s}\sum_{v \in V_c} y_{sv} \le 1 && \forall c && \text{(5) category diversity}
\end{aligned}
$$

**Linking arcs and last stop** (linearization of products of binaries)

$$
\begin{aligned}
&z_{sutv} \ge x_{sut} + y_{s+1,v} - 1 && \forall s<S,\, u \ne v,\, t \in A_{su} && \text{(6)}\\
&\ell_{svt} \ge x_{svt} - a_{s+1} && \forall s<S,\, v,\, t && \text{(7a)}\\
&\ell_{Svt} \ge x_{Svt} && \forall v,\, t && \text{(7b)}
\end{aligned}
$$

**Time feasibility** (the first stop is handled by $A_{1v}$, the horizon by $A_v$)

$$
\tau_{s+1} \ge \tau_s + \textstyle\sum_v \delta_v\, y_{sv} + \sum_{u,t,v} d_{uv}(t+\delta_u)\, z_{sutv} - M\,(1-a_{s+1}) \qquad \forall s<S \qquad \text{(8)}
$$

**Budget**

$$
\textstyle\sum_{s,v} \pi_v\, y_{sv} \le B_k \qquad \forall k \in K \qquad \text{(9)}
$$

Since every member pays the same price, (9) is equivalent to a single constraint with $\min_k B_k$: the poorest
member's budget binds. We keep the per-member form because its dual values show **whose** budget restricts the
group (sensitivity analysis, E5).

### 7.1 Flow formulation (default in code): same integer solutions, tighter LP

Constraints (6)–(8) are correct but give a weak LP relaxation: in a fractional solution
$x_{sut} + y_{s+1,v} - 1 \le 0$, so $z$ can be 0 and the big-M in (8) switches the time constraint off.
The **flow formulation** replaces (6), (7a) and (8) by

$$
\begin{aligned}
&\textstyle\sum_{v} z_{sutv} \le x_{sut} && \forall s<S,\, u,\, t && \text{(6'a) at most one outgoing arc}\\
&\textstyle\sum_{u,t} z_{sutv} = y_{s+1,v} && \forall s<S,\, v && \text{(6'b) every used stop has one incoming arc}\\
&x_{s+1,v,t'} \le \textstyle\sum_{(u,t):\, \text{arr}(u,t,v) \le t'} z_{sutv} && \forall s<S,\, v,\, t' \in A_{s+1,v} && \text{(8') arrive before starting}\\
&\ell_{svt} \ge x_{svt} - \textstyle\sum_{v'} z_{svtv'} && \forall s<S,\, v,\, t && \text{(7'a) last if no outgoing arc}
\end{aligned}
$$

with $\text{arr}(u,t,v) = t + \delta_u + d_{uv}(t+\delta_u)$. Arcs with $\text{arr}(u,t,v) > \max A_{s+1,v}$ are never
created (preprocessing). No big-M is needed. For integer $x$ both formulations have the same feasible itineraries;
this is checked against brute force in `tests/test_milp.py`.

**Measured effect** (synthetic, $|K|=4$, $S=3$, conflicting group, CBC, one seed; full study in E1):

| $|V|$ | big-M time | flow time | big-M LP gap | flow LP gap |
|---|---|---|---|---|
| 10 | 3.9 s | 0.3 s | 34.8 % | 6.3 % |
| 15 | 16.7 s | 0.7 s | 24.2 % | 10.3 % |
| 20 | 39.0 s | 2.3 s | 24.3 % | 8.2 % |

LP gap = (LP bound − MILP optimum) / MILP optimum. A stronger formulation is the main reason branch and bound
becomes practical; this comparison is one of the paper's results.

**Remark (tightness of the linearization).** $z$ and $\ell$ are only bounded from below and appear in the objective
with a negative sign (travel cost) and in (8) as consumed time. Any optimal solution therefore sets them to the
smallest feasible value, which equals the product of the binaries. They need not be declared integer.

## 8. Problem class and complexity

- **Class:** mixed-integer linear program (MILP); binaries $x$, continuous $z,\ell,U,\eta$. Not convex.
- **Relation to known problems:** with $|K| = 1$, $\lambda = 1$, no budget, no weather and constant traffic, the
  model is a time-indexed **Orienteering Problem with Time Windows** (OPTW); with traffic it is a
  **Time-Dependent OPTW**. OP is NP-hard (Golden, Levy, Vohra 1987), so our problem is NP-hard when $S$ is part of
  the input.
- **Critical note:** for a *fixed* small $S$, brute-force enumeration is polynomial, $O\big((|V|\,|T|)^S\big)$,
  but already for $|V|=200$, $|T|=24$, $S=4$ this is $4800^4 \approx 5\cdot10^{14}$ candidate itineraries. We use brute force
  only as an **independent verifier** on tiny instances.
- **Model size:** $|x| \le S\,|V|\,|T|$ binaries, $|z| \le (S-1)\,|V|^2\,|T|$ continuous variables. The time-indexed
  arcs dominate (≈ 1.9 M for $|V| = 200$, $S = 3$). For large instances arcs are pruned to the $n$ nearest
  neighbors of $u$; this is a **heuristic restriction** of the MILP and is reported as such.
- **Weak spot:** big-M in (8) weakens the LP relaxation; the flow formulation (§7.1) reduces but does not remove the LP gap. The LP bound (and its duals) are therefore only approximate; we
  measure this gap explicitly instead of hiding it.

## 9. Special case $S = 1$ (single venue): enumeration baseline

With one stop there are no arcs and no coupling: each admissible pair $(v,t)$ is evaluated directly,

$$
\text{score}(v,t) = \lambda\,\overline{U}(v,t) + (1-\lambda)\min_k U_k(v,t), \quad
U_k(v,t) = p_{kv} - \alpha\big(h_{kv}(t) + h_{kv}(t+\delta_v)\big),
$$

subject to $\pi_v \le \min_k B_k$, and the best pair is found in $O(|K|\,|V|\,|T|)$ time (≈ 5 000 pairs, milliseconds).
This is the "naive" planner a user would write by hand. It serves as a **baseline** and as the motivation for
optimization: experiment E1 shows how the search space and the MILP runtime grow from $S = 1$ to $S = 4$.

## 10. Solution methods (summary, details in the paper)

| Method | Output | Why it fits the structure |
|---|---|---|
| Enumeration ($S=1$) | exact optimum, trivial | no coupling between decisions |
| Branch and bound (CBC via PuLP; HiGHS as backup) | optimum + certificate (gap = 0) | MILP of moderate size on small/medium instances |
| LP relaxation | upper bound, duals of (9) | sensitivity analysis; approximate for the integer problem |
| Brute force (tiny instances) | exact optimum | independent correctness check of the MILP |
| Greedy | fast feasible plan | baseline |
| Simulated Annealing | near-optimal plan on large instances | solution = short sequence of (venue, slot); time-dependent travel and feasibility are cheap to simulate exactly, without big-M |

## 11. Default parameter values (initial, to be tuned)

| Parameter | Value |
|---|---|
| $\Delta$ | 15 min (sensitivity: 5, 10, 30 min → trade-off time resolution vs. model size) |
| Horizon | 18:00–24:00 ($|T| = 24$ for $\Delta = 15$) |
| $S$ | 3 (experiments: 1–4) |
| $\alpha$ | 0.5 utility per slot |
| $\beta$ | 0.25 utility per idle slot |
| $\lambda$ | 0.5 (swept 0 → 1 in E3) |
| $\delta_v$ | restaurant 6, café 4, cinema 8, bowling 6, bar 6, park 4 slots |
| $\varphi_t$ | see §3.1 |
| Outdoor venues (park, beach) | open until 22:00 (no night-time visits) |
| $|K|$ | 3–12 |
| $|V|$ | 10–200 |
