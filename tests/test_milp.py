import pytest

from src.generator import generate_instance
from src.instance import discretize
from src.model_milp import solve_milp
from src.solution import brute_force, evaluate


@pytest.mark.parametrize("formulation", ["flow", "bigM"])
@pytest.mark.parametrize("seed,lam", [(0, 0.0), (1, 0.5), (2, 1.0), (3, 0.5)])
def test_milp_matches_brute_force(formulation, seed, lam):
    weather = "evening_rain" if seed % 2 == 0 else "storm"
    D = discretize(generate_instance(6, 3, group_type="conflicting", weather=weather, seed=seed))
    _, best, _ = brute_force(D, 3, alpha=0.5, lam=lam)
    res = solve_milp(D, S=3, alpha=0.5, lam=lam, formulation=formulation)
    ev = evaluate(D, res.itinerary, alpha=0.5, lam=lam, max_stops=3)
    assert ev.feasible, ev.violations
    assert res.objective == pytest.approx(best.objective, abs=1e-6)
    assert ev.objective == pytest.approx(best.objective, abs=1e-6)


def test_lp_relaxation_is_an_upper_bound():
    D = discretize(generate_instance(10, 4, group_type="conflicting", seed=1))
    for formulation in ("flow", "bigM"):
        mip = solve_milp(D, S=3, formulation=formulation)
        lp = solve_milp(D, S=3, relax=True, formulation=formulation)
        assert lp.objective >= mip.objective - 1e-6


def test_flow_lp_is_tighter_than_bigm():
    D = discretize(generate_instance(10, 4, group_type="conflicting", seed=1))
    lp_flow = solve_milp(D, S=3, relax=True, formulation="flow").objective
    lp_bigm = solve_milp(D, S=3, relax=True, formulation="bigM").objective
    assert lp_flow < lp_bigm


def test_single_stop_matches_enumeration():
    D = discretize(generate_instance(12, 4, seed=4))
    _, best, _ = brute_force(D, 1)
    res = solve_milp(D, S=1)
    assert res.objective == pytest.approx(best.objective, abs=1e-6)


def test_outdoor_never_chosen_in_all_rain():
    inst = generate_instance(15, 4, weather="all_rain", seed=6)
    D = discretize(inst)
    res = solve_milp(D, S=3)
    assert all(not inst.venues[v].outdoor for v, _ in res.itinerary)
