import numpy as np

from src.generator import generate_instance
from src.instance import Instance, _fifo_correct, discretize


def test_generator_is_deterministic():
    a = generate_instance(15, 4, seed=7)
    b = generate_instance(15, 4, seed=7)
    assert a == b


def test_json_roundtrip(tmp_path):
    inst = generate_instance(10, 3, seed=1)
    path = tmp_path / "inst.json"
    inst.to_json(path)
    assert Instance.from_json(path) == inst


def test_outdoor_venues_not_admissible_in_rain():
    inst = generate_instance(40, 4, weather="evening_rain", seed=3)
    D = discretize(inst, delta=15)
    for v, venue in enumerate(inst.venues):
        if not venue.outdoor:
            continue
        for t in D.admissible[v]:
            occupied = range(t, t + D.dur[v])
            assert all(D.weather[tau] == "clear" for tau in occupied)


def test_all_rain_removes_every_outdoor_slot():
    inst = generate_instance(40, 4, weather="all_rain", seed=3)
    D = discretize(inst, delta=15)
    for v, venue in enumerate(inst.venues):
        if venue.outdoor:
            assert D.admissible[v] == []


def test_visits_fit_horizon_and_opening_hours():
    inst = generate_instance(40, 4, seed=5)
    D = discretize(inst, delta=15)
    for v, venue in enumerate(inst.venues):
        for t in D.admissible[v]:
            assert t + D.dur[v] <= D.T
            assert venue.open_min <= t * D.delta
            assert (t + D.dur[v]) * D.delta <= venue.close_min


def test_fifo_property_holds():
    inst = generate_instance(30, 5, traffic="rush_hour", weather="storm", seed=11)
    D = discretize(inst, delta=15)
    t = np.arange(D.T + 1)
    arrival_d = D.d + t[:, None, None]
    arrival_h = D.h + t[:, None, None]
    assert (np.diff(arrival_d, axis=0) >= 0).all()
    assert (np.diff(arrival_h, axis=0) >= 0).all()


def test_fifo_correct_lets_traveller_wait():
    raw = np.array([5, 2, 2])  # leaving at t=0 arrives at 5, leaving at t=1 arrives at 3
    assert list(_fifo_correct(raw)) == [3, 2, 2]


def test_rush_hour_is_slower_than_free_flow():
    slow = discretize(generate_instance(20, 3, traffic="rush_hour", weather="clear", seed=2))
    fast = discretize(generate_instance(20, 3, traffic="none", weather="clear", seed=2))
    assert (slow.d[0] >= fast.d[0]).all() and (slow.d[0] > fast.d[0]).any()


def test_first_stop_requires_everyone_to_arrive():
    inst = generate_instance(20, 4, seed=9)
    D = discretize(inst)
    for v in range(len(inst.venues)):
        for t in D.admissible_at_stop(0, v):
            assert all(D.h[0, k, v] <= t for k in range(len(inst.members)))
