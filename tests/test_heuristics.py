import pytest

from src.generator import generate_instance
from src.heuristics import _decode, _encode, greedy, simulated_annealing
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


# ----------------------------------------------------------------------------- simulated annealing
@pytest.mark.parametrize("group_type", ["harmonious", "conflicting", "random"])
@pytest.mark.parametrize("weather", ["evening_rain", "storm", "all_rain"])
def test_sa_is_feasible(group_type, weather):
    D = discretize(generate_instance(20, 5, group_type=group_type, weather=weather, seed=7))
    res = simulated_annealing(D, S=3, n_iter=3000, seed=1)
    ev = evaluate(D, res.itinerary, max_stops=3)
    assert ev.feasible, ev.violations
    assert res.objective == pytest.approx(ev.objective)


@pytest.mark.parametrize("seed,lam", [(0, 0.0), (1, 0.5), (2, 1.0), (3, 0.5)])
def test_sa_matches_brute_force_on_tiny_instances(seed, lam):
    weather = "evening_rain" if seed % 2 == 0 else "storm"
    D = discretize(generate_instance(6, 3, group_type="conflicting", weather=weather, seed=seed))
    _, best, _ = brute_force(D, 3, lam=lam)
    assert simulated_annealing(D, S=3, lam=lam, seed=0).objective == pytest.approx(best.objective, abs=1e-6)


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_sa_between_greedy_and_milp(seed):
    D = discretize(generate_instance(15, 4, group_type="conflicting", seed=seed))
    mip = solve_milp(D, S=3).objective
    sa = simulated_annealing(D, S=3, n_iter=5000, seed=seed).objective
    assert greedy(D, S=3).objective - 1e-9 <= sa <= mip + 1e-6


def test_sa_avoids_outdoor_in_all_rain():
    inst = generate_instance(15, 4, weather="all_rain", seed=6)
    res = simulated_annealing(discretize(inst), S=3, n_iter=3000)
    assert all(not inst.venues[v].outdoor for v, _ in res.itinerary)


def test_sa_is_reproducible_with_seed():
    D = discretize(generate_instance(15, 4, seed=3))
    a = simulated_annealing(D, n_iter=3000, seed=5)
    b = simulated_annealing(D, n_iter=3000, seed=5)
    assert a.itinerary == b.itinerary


def test_sa_respects_time_limit():
    D = discretize(generate_instance(30, 4, seed=3))
    assert simulated_annealing(D, n_iter=10**7, time_limit=0.2).runtime_s < 1.0


def test_encoding_roundtrip():
    D = discretize(generate_instance(20, 4, seed=0))
    for itin in (greedy(D).itinerary, solve_milp(D, S=3).itinerary):
        assert _decode(D, _encode(D, itin)) == itin


def test_sa_finds_late_first_stop():
    # regression: the optimum starts the first stop late (genes [(0, 9), (5, 0)]); before the
    # random first-stop jump, SA found it in only 7 of 10 seeds
    D = discretize(generate_instance(7, 4, group_type="conflicting", weather="clear",
                                     traffic="rush_hour", seed=149))
    _, best, _ = brute_force(D, 2, alpha=1.0, lam=1.0, beta=0.0)
    for seed in range(5):
        res = simulated_annealing(D, S=2, alpha=1.0, lam=1.0, beta=0.0, seed=seed)
        assert res.objective == pytest.approx(best.objective, abs=1e-9)
