import matplotlib

matplotlib.use("Agg")

import folium  # noqa: E402
import pytest  # noqa: E402

from src.generator import generate_instance  # noqa: E402
from src.heuristics import greedy  # noqa: E402
from src.instance import discretize  # noqa: E402
from src.plotting import itinerary_table, plot_route, plot_utilities, route_map  # noqa: E402
from src.solution import Evaluation  # noqa: E402


@pytest.fixture(scope="module")
def solved():
    inst = generate_instance(20, 4, group_type="conflicting", weather="storm", seed=2)
    D = discretize(inst)
    return inst, D, greedy(D, S=3)


def test_itinerary_table_matches_itinerary(solved):
    inst, D, res = solved
    rows = itinerary_table(inst, D, res.itinerary)
    assert [r["venue"] for r in rows] == [v for v, _ in res.itinerary]
    for row, (v, t) in zip(rows, res.itinerary):
        assert row["start"] == D.slot_clock(t)
        assert row["end"] == D.slot_clock(t + D.dur[v])
        assert isinstance(row["category"], str)
        if row["outdoor"]:
            assert row["weather"] == ["clear"]


def test_route_map_has_route_and_homes(solved):
    inst, D, res = solved
    fmap = route_map(inst, D, res.itinerary, res.evaluation)
    html = fmap.get_root().render()
    assert isinstance(fmap, folium.Map)
    assert html.count("L.polyline") == (len(res.itinerary) - 1) + 2 * len(inst.members)
    for m in inst.members:
        assert m.name in html


def test_static_plots_draw(solved):
    inst, D, res = solved
    ax = plot_route(inst, D, res.itinerary, title="t")
    assert ax.get_title() == "t"
    ax = plot_utilities(res.evaluation, [m.name for m in inst.members])
    assert len(ax.patches) == len(inst.members)


def test_plot_utilities_rejects_infeasible():
    with pytest.raises(ValueError):
        plot_utilities(Evaluation(False))


def test_member_positions_follow_the_plan():
    from src.plotting import member_positions, timeline_map

    inst = generate_instance(12, 3, seed=5)
    D = discretize(inst)
    res = greedy(D, S=3)
    itin = res.itinerary
    v0, t0 = itin[0]
    vl, tl = itin[-1]
    homes = [(m.lat, m.lon) for m in inst.members]
    first = (inst.venues[v0].lat, inst.venues[v0].lon)
    # at 18:00 everyone who still has to travel is at home or on the way; at the first start all are there
    assert member_positions(inst, D, itin, t0 * D.delta) == [first] * len(homes)
    # during the last visit everyone is at the last venue
    last = (inst.venues[vl].lat, inst.venues[vl].lon)
    assert member_positions(inst, D, itin, tl * D.delta) == [last] * len(homes)
    # long after the evening everyone is home
    assert member_positions(inst, D, itin, 10_000) == homes
    html = timeline_map(inst, D, itin).get_root().render()
    assert "TimestampedGeoJson" in html or "timeDimension" in html
