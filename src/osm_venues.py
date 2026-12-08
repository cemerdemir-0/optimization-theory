"""Real venues for Antalya from OpenStreetMap.

Downloads restaurants, cafes, bars, cinemas, bowling alleys, parks and beaches inside the study
bounding box (Overpass API via osmnx), turns them into :class:`src.instance.Venue` records and
writes ``data/processed/venues.csv``. The CSV is small and committed, so experiments do not need
network access; this script only has to be re-run to refresh the data.

What comes from OSM: name, category, location (polygon centroids for parks/beaches), the raw
``opening_hours`` tag (kept for reference). What OSM does not provide is filled in per category
exactly like the synthetic generator (``src/generator.py``, ``CATEGORIES``): price, visit duration,
indoor/outdoor and opening hours (category defaults; parsing ``opening_hours`` is out of scope, see
docs/decisions.md). Quality q_v has no OSM source either and is drawn reproducibly from the seed.

Usage:
    python -m src.osm_venues --out data/processed/venues.csv --seed 42
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import numpy as np

from src.generator import BBOX, CATEGORIES, haversine_km
from src.instance import Venue

# category -> OSM tags that identify it (first match wins, in this order)
OSM_TAGS: dict[str, dict[str, list[str]]] = {
    "cinema": {"amenity": ["cinema"]},
    "bowling": {"leisure": ["bowling_alley"]},
    "restaurant": {"amenity": ["restaurant"]},
    "cafe": {"amenity": ["cafe"]},
    "bar": {"amenity": ["bar", "pub"]},
    "park": {"leisure": ["park"]},
    "beach": {"natural": ["beach"]},
}
# Study box of src/generator.py, extended south to 36.84 so the coastline (Konyaalti, Falez, Lara
# side beaches) is inside: the synthetic box cuts the coast at 36.86. Homes keep the original box.
VENUE_BBOX = {"lat": (36.840, BBOX["lat"][1]), "lon": BBOX["lon"]}
DEDUP_KM = 0.1  # same name and category within 100 m -> one venue (OSM often has node + building)
CSV_FIELDS = ["id", "name", "category", "lat", "lon", "outdoor", "price", "quality", "open_min",
              "close_min", "duration_min", "osm_id", "osm_opening_hours"]


def classify(tags: dict) -> str | None:
    """Category of an OSM object from its tags, or None if it is not a candidate venue."""
    for cat, rule in OSM_TAGS.items():
        for key, values in rule.items():
            if tags.get(key) in values:
                return cat
    return None


def _clean(value) -> str | None:
    """OSM attribute -> stripped string, or None for missing values (NaN in GeoDataFrames)."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    return text or None


def records_to_venues(records: list[dict], seed: int = 42,
                      horizon_start_h: int = 18) -> tuple[list[Venue], list[dict]]:
    """Turn raw OSM records into venues.

    records: dicts with ``tags`` (dict), ``lat``, ``lon`` and ``osm_id``.
    Unnamed objects are dropped (they cannot be shown to a user), duplicates (same name and
    category within ``DEDUP_KM``) are merged. Output order is sorted by (category, name, osm_id)
    so the result does not depend on the download order; attributes not in OSM are then drawn
    from ``seed``. Returns (venues, extra) where ``extra[i]`` holds osm_id and opening_hours.
    """
    kept: list[dict] = []
    for r in records:
        cat = classify(r["tags"])
        name = _clean(r["tags"].get("name"))
        if cat is None or name is None:
            continue
        if any(k["category"] == cat and k["name"] == name
               and haversine_km(k["lat"], k["lon"], r["lat"], r["lon"]) < DEDUP_KM for k in kept):
            continue
        kept.append(dict(category=cat, name=name, lat=round(float(r["lat"]), 6),
                         lon=round(float(r["lon"]), 6), osm_id=str(r["osm_id"]),
                         opening_hours=_clean(r["tags"].get("opening_hours"))))
    kept.sort(key=lambda k: (k["category"], k["name"], k["osm_id"]))

    rng = np.random.default_rng(seed)
    venues, extra = [], []
    for i, k in enumerate(kept):
        cfg = CATEGORIES[k["category"]]
        lo, hi = cfg["price"]
        open_h, close_h = cfg["hours"]
        venues.append(Venue(
            id=i, name=k["name"], category=k["category"], lat=k["lat"], lon=k["lon"],
            outdoor=cfg["outdoor"],
            price=float(round(rng.uniform(lo, hi) / 10) * 10),
            quality=round(float(rng.uniform(0.5, 1.0)), 3),
            open_min=(open_h - horizon_start_h) * 60,
            close_min=(close_h - horizon_start_h) * 60,
            duration_min=cfg["duration"],
        ))
        extra.append(dict(osm_id=k["osm_id"], osm_opening_hours=k["opening_hours"] or ""))
    return venues, extra


def fetch_osm_records(bbox: dict = VENUE_BBOX) -> list[dict]:
    """Download candidate venues inside ``bbox`` from the Overpass API (needs internet)."""
    import osmnx as ox

    ox.settings.use_cache = True
    ox.settings.cache_folder = "cache/osmnx"
    ox.settings.overpass_rate_limit = False  # the /status endpoint is often down even when queries work
    ox.settings.requests_timeout = 300  # the public server is slow at busy times
    tags: dict[str, list[str]] = {}
    for rule in OSM_TAGS.values():
        for key, values in rule.items():
            tags.setdefault(key, []).extend(values)
    (south, north), (west, east) = bbox["lat"], bbox["lon"]
    gdf = ox.features_from_bbox((west, south, east, north), tags=tags)
    # centroids in a metric CRS, then back to lat/lon
    centroids = gdf.geometry.to_crs(gdf.estimate_utm_crs()).centroid.to_crs(4326)
    records = []
    for (element, osm_id), row, point in zip(gdf.index, gdf.to_dict("records"), centroids):
        records.append(dict(tags={k: v for k, v in row.items() if k != "geometry"},
                            lat=point.y, lon=point.x, osm_id=f"{element}/{osm_id}"))
    return records


def write_venues_csv(venues: list[Venue], extra: list[dict], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for v, e in zip(venues, extra):
            w.writerow({**v.__dict__, **e})


def read_venues_csv(path: str | Path) -> list[Venue]:
    with Path(path).open(encoding="utf-8") as f:
        return [Venue(id=int(r["id"]), name=r["name"], category=r["category"], lat=float(r["lat"]),
                      lon=float(r["lon"]), outdoor=r["outdoor"] == "True", price=float(r["price"]),
                      quality=float(r["quality"]), open_min=int(r["open_min"]),
                      close_min=int(r["close_min"]), duration_min=int(r["duration_min"]))
                for r in csv.DictReader(f)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data/processed/venues.csv")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    venues, extra = records_to_venues(fetch_osm_records(), seed=args.seed)
    write_venues_csv(venues, extra, args.out)
    counts = {c: sum(v.category == c for v in venues) for c in CATEGORIES}
    print(f"wrote {args.out}: {len(venues)} venues {counts}")


if __name__ == "__main__":
    main()
