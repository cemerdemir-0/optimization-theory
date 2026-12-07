import pytest

from src.generator import generate_instance
from src.heuristics import greedy
from src.instance import discretize
from src.model_milp import solve_milp
from src.solution import brute_force, evaluate


@pytest.mark.parametrize("rule", ["ratio", "gain"])
@pytest.mark.parametrize("group_type", ["harmonious", "conflicting", "random"])
@pytest.mark.parametrize("weather", ["evening_rain", "storm", "all_rain"])
def test_greedy_is_feasible(rule, group_type, weather):
    D = discretize(generate_instance(20, 5, group_type=group_type, weather=weather, seed=7))
    res = greedy(D, S=3, rule=rule)
    ev = evaluate(D, res.itinerary, max_stops=3)
    assert ev.feasible, ev.violations
    assert 1 <= len(res.itinerary) <= 3
    assert res.objective == pytest.approx(ev.objective)


@pytest.mark.parametrize("seed,lam", [(0, 0.0), (1, 0.5), (2, 1.0)])
def test_greedy_never_beats_milp(seed, lam):
    D = discretize(generate_instance(10, 4, group_type="conflicting", seed=seed))
    mip = solve_milp(D, S=3, lam=lam)
    for rule in ("ratio", "gain"):
        assert greedy(D, S=3, lam=lam, rule=rule).objective <= mip.objective + 1e-6


def test_greedy_single_stop_is_optimal():
    D = discretize(generate_instance(12, 4, seed=4))
    _, best, _ = brute_force(D, 1)
    assert greedy(D, S=1, rule="gain").objective == pytest.approx(best.objective, abs=1e-6)


def test_greedy_avoids_outdoor_in_all_rain():
    inst = generate_instance(15, 4, weather="all_rain", seed=6)
    res = greedy(discretize(inst), S=3)
    assert all(not inst.venues[v].outdoor for v, _ in res.itinerary)


def test_greedy_is_deterministic():
    D = discretize(generate_instance(15, 4, seed=3))
    assert greedy(D).itinerary == greedy(D).itinerary
