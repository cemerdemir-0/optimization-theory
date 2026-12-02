# Mathematical Model

> Single source of truth for the formulation. `src/model_milp.py` must implement exactly this model;
> if one changes, update the other in the same commit.

## 1. Informal description

A group of $|K|$ friends plans an evening of at most $S$ consecutive stops (e.g. dinner → bowling → café).
Members start from and return to different homes. Each venue has a category, a price, opening hours, a visit
duration and an indoor/outdoor flag. The hourly weather forecast makes outdoor venues infeasible in rainy or stormy
time slots. We choose **which venues, in which order and at which start times** so that the group is, on average,
happy (efficiency) and no member is very unhappy (fairness), while respecting time and money budgets.

## 2. Sets and indices

| Symbol | Meaning |
|---|---|
| $k \in K$ | group members |
| $v, u \in V$ | candidate venues |
| $c \in C$ | venue categories (restaurant, café, cinema, park, …); $V_c \subseteq V$ venues of category $c$ |
| $s \in \{1,\dots,S\}$ | stop positions in the itinerary |
| $t \in T = \{0,\dots,|T|-1\}$ | time slots of length $\Delta$ (default $\Delta = 15$ min, 18:00–24:00 → $|T| = 24$) |
| $A_v \subseteq T$ | **admissible start slots** of venue $v$ (precomputed, see §4) |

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
| $d_{uv}$ | travel time between venues, in slots ($\lceil \text{minutes}/\Delta \rceil$) | Dijkstra on road graph |
| $h_{kv}$ | travel time from home of $k$ to $v$, in slots | Dijkstra on road graph |
| $\alpha \ge 0$ | utility lost per slot of travel | parameter |
| $\lambda \in [0,1]$ | efficiency–fairness weight | parameter (swept in E3) |
| $M$ | big-M constant, $M = |T| + \max_v \delta_v + \max_{u,v} d_{uv}$ | derived |

## 4. Preprocessing: admissible start slots (weather + opening hours)

A visit of $v$ starting at $t$ occupies slots $t,\dots,t+\delta_v-1$. Then

$$
A_v = \Big\{ t \in T \;:\; t+\delta_v \le |T|,\;\; \text{open}_{v\tau}=1 \text{ and } \big(o_v = 0 \lor w_\tau = \text{clear}\big)\;\; \forall \tau \in \{t,\dots,t+\delta_v-1\} \Big\}.
$$

Weather and opening hours are therefore **hard constraints enforced by variable elimination**: variables
$x_{svt}$ with $t \notin A_v$ are never created. This keeps the model small and the LP relaxation tighter.

## 5. Decision variables

| Variable | Domain | Meaning |
|---|---|---|
| $x_{svt}$ | $\{0,1\}$, $t \in A_v$ | stop $s$ is venue $v$ starting in slot $t$ |
| $y_{sv}$ | $[0,1]$ (implied binary) | stop $s$ is venue $v$; $y_{sv} = \sum_{t\in A_v} x_{svt}$ |
| $a_s$ | $[0,1]$ (implied binary) | stop $s$ is used; $a_s = \sum_v y_{sv}$ |
| $\tau_s$ | $\mathbb{R}_{\ge 0}$ | start slot of stop $s$; $\tau_s = \sum_{v,t} t\, x_{svt}$ |
| $z_{suv}$ | $[0,1]$, $s<S$ | stop $s$ is $u$ **and** stop $s{+}1$ is $v$ (travel arc) |
| $\ell_{sv}$ | $[0,1]$ | stop $s$ is $v$ **and** it is the last stop (return trip home) |
| $U_k$ | $\mathbb{R}$ | net utility of member $k$ |
| $\eta$ | $\mathbb{R}$ | utility of the least happy member |

Only $x$ is declared integer; $y, a, \tau$ are linear expressions of $x$, and $z, \ell$ are continuous
linearizations that are tight at the optimum because they only appear with a cost (see remark in §7).

## 6. Objective

$$
\max \;\; \lambda \,\frac{1}{|K|}\sum_{k\in K} U_k \;+\; (1-\lambda)\,\eta
$$

- $\lambda = 1$: **utilitarian** (average satisfaction), $\lambda = 0$: **egalitarian / least misery**.

Net utility of a member = enjoyment of the visited venues minus travel burden:

$$
U_k = \sum_{s,v} p_{kv}\, y_{sv} \;-\; \alpha\Big(\underbrace{\sum_v h_{kv}\, y_{1v}}_{\text{home}\to\text{first}} + \underbrace{\sum_{s,v} h_{kv}\, \ell_{sv}}_{\text{last}\to\text{home}} + \underbrace{\sum_{s<S}\sum_{u,v} d_{uv}\, z_{suv}}_{\text{shared legs}}\Big) \qquad \forall k
$$

$$
\eta \le U_k \qquad \forall k \in K
$$

Home travel differs per member, so a member living far from the chosen area loses utility: this is what makes
the **fairness** term meaningful beyond preferences.

## 7. Constraints

**Itinerary structure**

$$
\begin{aligned}
&\textstyle\sum_{v}\sum_{t\in A_v} x_{svt} = a_s \le 1 && \forall s && \text{(1) one venue per stop}\\
&a_{s+1} \le a_s && \forall s<S && \text{(2) no gaps: stops are filled in order}\\
&a_1 = 1 && && \text{(3) at least one stop}\\
&\textstyle\sum_{s} y_{sv} \le 1 && \forall v && \text{(4) each venue at most once}\\
&\textstyle\sum_{s}\sum_{v \in V_c} y_{sv} \le 1 && \forall c && \text{(5) category diversity}
\end{aligned}
$$

**Linking arcs and last stop** (linearization of products of binaries)

$$
\begin{aligned}
&z_{suv} \ge y_{su} + y_{s+1,v} - 1 && \forall s<S,\, u \ne v && \text{(6)}\\
&\ell_{sv} \ge y_{sv} - a_{s+1} && \forall s<S,\, v && \text{(7a)}\\
&\ell_{Sv} \ge y_{Sv} && \forall v && \text{(7b)}
\end{aligned}
$$

**Time feasibility**

$$
\begin{aligned}
&\tau_1 \ge \textstyle\sum_v \big(\max_{k} h_{kv}\big)\, y_{1v} && && \text{(8) everyone can reach the first stop}\\
&\tau_{s+1} \ge \tau_s + \textstyle\sum_v \delta_v\, y_{sv} + \sum_{u,v} d_{uv}\, z_{suv} - M\,(1-a_{s+1}) && \forall s<S && \text{(9) visit + travel before next stop}
\end{aligned}
$$

The end of the horizon is enforced by the definition of $A_v$ ($t+\delta_v \le |T|$). Constraint (8) assumes the
group may leave home at 18:00 ($t=0$).

**Budget**

$$
\textstyle\sum_{s,v} \pi_v\, y_{sv} \le B_k \qquad \forall k \in K \qquad \text{(10)}
$$

Since every member pays the same price, (10) is equivalent to a single constraint with $\min_k B_k$: the poorest
member's budget binds. We keep the per-member form because its dual values show **whose** budget restricts the
group (sensitivity analysis, E5).

**Remark (tightness of the linearization).** $z$ and $\ell$ are only bounded from below and appear in the objective
with a negative sign (travel cost) and in (9) as consumed time. Any optimal solution therefore sets them to the
smallest feasible value, which equals the product of the binaries. They need not be declared integer.

## 8. Problem class and complexity

- **Class:** mixed-integer linear program (MILP); binaries $x$, continuous $z,\ell,U,\eta$. Not convex.
- **Relation to known problems:** with $|K| = 1$, $\lambda = 1$, no budget and no weather, the model is a
  time-indexed **Orienteering Problem with Time Windows** (OPTW). OP is NP-hard (Golden, Levy, Vohra 1987), so our
  problem is NP-hard when $S$ is part of the input.
- **Critical note:** for a *fixed* small $S$, brute-force enumeration is polynomial, $O\big((|V|\,|T|)^S\big)$,
  but already for $|V|=200$, $|T|=24$, $S=4$ this is $\approx 5\cdot10^{14}$ candidate itineraries. We use brute
  force only as an **independent verifier** on tiny instances.
- **Model size:** $|x| \le S\,|V|\,|T|$ binaries, $|z| \le (S-1)\,|V|^2$ continuous variables. The $|V|^2$ arcs
  dominate; for large instances arcs can be pruned to the $n$ nearest neighbors (heuristic, reported as such).
- **Weak spot:** big-M in (9) weakens the LP relaxation. The LP bound (and its duals) are therefore loose; we
  measure this gap explicitly instead of hiding it.

## 9. Solution methods (summary, details in the paper)

| Method | Output | Why it fits the structure |
|---|---|---|
| Branch and bound (CBC via PuLP) | optimum + certificate (gap = 0) | MILP with moderate size on small/medium instances |
| LP relaxation | upper bound, duals of (10) and of the horizon | sensitivity analysis; approximate for the integer problem |
| Brute force | exact optimum on tiny instances | independent correctness check of the MILP |
| Greedy | fast feasible plan | baseline |
| Simulated Annealing | near-optimal plan on large instances | solution = short sequence of (venue, slot); feasibility easy to check, neighborhood moves cheap |

## 10. Default parameter values (initial, to be tuned)

| Parameter | Value |
|---|---|
| $\Delta$ | 15 min |
| Horizon | 18:00–24:00 ($|T| = 24$) |
| $S$ | 3 (experiments up to 5) |
| $\alpha$ | 0.5 utility per slot |
| $\lambda$ | 0.5 (swept 0 → 1 in E3) |
| $\delta_v$ | restaurant 6, café 4, cinema 8, bowling 6, bar 6, park 4 slots |
| $|K|$ | 3–12 |
| $|V|$ | 10–200 |
