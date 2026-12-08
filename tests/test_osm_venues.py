"""OSM venue pipeline, tested offline on hand-made records (no network access needed)."""
from collections import Counter

import pytest

from src.generator import CATEGORIES, generate_instance, instance_from_venues, sample_venues
from src.heuristics import simulated_annealing
from src.instance import discretize
from src.osm_venues import classify, read_venues_csv, records_to_venues, write_venues_csv
from src.solution import evaluate


def rec(osm_id, lat, lon, **tags):
    return dict(osm_id=osm_id, lat=lat, lon=lon, tags=tags)


RECORDS = [
    rec("node/1", 36.885, 30.70, amenity="cafe", name="Kahve Durağı", opening_hours="08:00-24:00"),
    rec("way/2", 36.8851, 30.7001, amenity="cafe", name="Kahve Durağı"),  # duplicate (~15 m away)
    rec("node/3", 36.90, 30.75, amenity="cafe", name="Kahve Durağı"),  # same name, far away: kept
    rec("node/4", 36.89, 30.71, amenity="restaurant", name="  Balıkçı  "),
    rec("node/5", 36.89, 30.72, amenity="restaurant"),  # unnamed: dropped
    rec("way/6", 36.88, 30.65, leisure="park", name="Karaalioğlu Parkı"),
    rec("way/7", 36.86, 30.78, natural="beach", name="Lara Plajı"),
    rec("node/8", 36.89, 30.69, amenity="pub", name="Old Pub"),
    rec("node/9", 36.90, 30.73, amenity="cinema", name="Sinema"),
    rec("way/10", 36.91, 30.74, leisure="bowling_alley", name="Bowling"),
    rec("node/11", 36.90, 30.73, amenity="pharmacy", name="Eczane"),  # not a venue: dropped
    rec("node/12", 36.90, 30.73, amenity="restaurant", name=float("nan")),  # NaN name: dropped
]


def test_classify():
    assert classify({"amenity": "pub"}) == "bar"
    assert classify({"leisure": "bowling_alley"}) == "bowling"
    assert classify({"natural": "beach"}) == "beach"
    assert classify({"amenity": "pharmacy"}) is None


def test_records_to_venues_filters_and_dedups():
    venues, extra = records_to_venues(RECORDS, seed=1)
    names = Counter((v.category, v.name) for v in venues)
    assert names[("cafe", "Kahve Durağı")] == 2  # duplicate merged, far one kept
    assert ("restaurant", "Balıkçı") in names  # whitespace stripped
    assert len(venues) == 8
    assert [v.id for v in venues] == list(range(len(venues)))
    assert {e["osm_id"] for e in extra} >= {"node/1", "way/6"}
    assert next(e for e in extra if e["osm_id"] == "node/1")["osm_opening_hours"] == "08:00-24:00"


def test_attributes_follow_category_defaults():
    venues, _ = records_to_venues(RECORDS, seed=1)
    for v in venues:
        cfg = CATEGORIES[v.category]
        assert v.outdoor == cfg["outdoor"]
        assert cfg["price"][0] <= v.price <= cfg["price"][1]
        assert 0.5 <= v.quality <= 1.0
        assert v.duration_min == cfg["duration"]
        assert v.close_min == (cfg["hours"][1] - 18) * 60


def test_result_does_not_depend_on_download_order():
    a, _ = records_to_venues(RECORDS, seed=3)
    b, _ = records_to_venues(list(reversed(RECORDS)), seed=3)
    # the duplicate pair keeps whichever comes first, so compare everything but the exact point
    assert [(v.name, v.category, v.price, v.quality) for v in a] == \
           [(v.name, v.category, v.price, v.quality) for v in b]


def test_csv_roundtrip(tmp_path):
    venues, extra = records_to_venues(RECORDS, seed=1)
    path = tmp_path / "venues.csv"
    write_venues_csv(venues, extra, path)
    assert read_venues_csv(path) == venues


def big_pool():
    return generate_instance(60, 1, seed=0).venues


def test_sample_venues_covers_categories_and_renumbers():
    import numpy as np
    pool = big_pool()
    sample = sample_venues(pool, 15, np.random.default_rng(0))
    assert len(sample) == 15 and len({(v.name, v.lat) for v in sample}) == 15
    assert {v.category for v in sample} == {v.category for v in pool}
    assert [v.id for v in sample] == list(range(15))
    assert len(sample_venues(pool, None, np.random.default_rng(0))) == len(pool)


@pytest.mark.parametrize("weather", ["clear", "all_rain"])
def test_instance_from_venues_is_solvable(weather):
    inst = instance_from_venues(big_pool(), 20, 4, weather=weather, seed=2)
    assert inst.meta["generator"] == "osm_venues" and len(inst.venues) == 20
    D = discretize(inst)
    res = simulated_annealing(D, S=3, n_iter=3000)
    assert evaluate(D, res.itinerary, max_stops=3).feasible
    if weather == "all_rain":
        assert all(not inst.venues[v].outdoor for v, _ in res.itinerary)
