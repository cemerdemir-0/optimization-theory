"""Synthetic instance generator.

Produces groups (homes, preferences, budgets), weather and traffic scenarios, and - until the
OpenStreetMap pipeline is ready - synthetic venues inside an Antalya-like bounding box with
haversine-based travel times. The OSM pipeline (``src/network.py``) will replace only the venue list
and the travel-time matrices; everything else stays the same.

Usage:
    python -m src.generator --venues 20 --members 4 --group harmonious --weather evening_rain \
        --seed 42 --out data/processed/instance_small.json
"""

from __future__ import annotations

import argparse
import math
from dataclasses import replace

import numpy as np

from src.instance import Instance, Member, Venue

# --------------------------------------------------------------------------- configuration
# Rough bounding box of central Antalya (Konyaalti - Muratpasa - Lara - Kepez).
BBOX = {"lat": (36.860, 36.930), "lon": (30.600, 30.800)}

# category -> (share of venues, outdoor, price range TL, duration min, open, close as clock hours)
CATEGORIES: dict[str, dict] = {
    "restaurant": dict(share=0.30, outdoor=False, price=(250, 900), duration=90, hours=(11, 23)),
    "cafe": dict(share=0.20, outdoor=False, price=(100, 300), duration=60, hours=(8, 24)),
    "bar": dict(share=0.10, outdoor=False, price=(250, 700), duration=90, hours=(18, 26)),
    "cinema": dict(share=0.08, outdoor=False, price=(180, 300), duration=120, hours=(10, 24)),
    "bowling": dict(share=0.07, outdoor=False, price=(200, 400), duration=90, hours=(12, 24)),
    "park": dict(share=0.15, outdoor=True, price=(0, 0), duration=60, hours=(0, 22)),
    "beach": dict(share=0.10, outdoor=True, price=(0, 50), duration=60, hours=(0, 22)),
}

# hourly weather for an 18:00-24:00 horizon
WEATHER_SCENARIOS: dict[str, list[str]] = {
    "clear": ["clear"] * 6,
    "evening_rain": ["clear", "clear", "rain", "rain", "clear", "clear"],  # rain 20:00-22:00
    "storm": ["clear", "storm", "storm", "rain", "rain", "clear"],  # storm 19:00-21:00
    "all_rain": ["rain"] * 6,
}

# congestion factor per 30-min departure block, 18:00-24:00 (docs/model.md, section 3.1)
TRAFFIC_PROFILES: dict[str, list[float]] = {
    "none": [1.0] * 12,
    "rush_hour": [1.5, 1.5, 1.5, 1.2, 1.2, 1.2, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
}

GROUP_TYPES = ("harmonious", "conflicting", "random")

NAMES = ["Ali", "Ayse", "Mert", "Zeynep", "Can", "Elif", "Emre", "Deniz", "Burak", "Selin",
         "Kerem", "Ece", "Onur", "Defne", "Arda", "Irem"]

DETOUR_FACTOR = 1.3  # road distance / straight-line distance (fallback until OSM is ready)
SPEED_KMH = 30.0  # average urban driving speed
OVERHEAD_MIN = 3.0  # parking / walking at both ends


# --------------------------------------------------------------------------- helpers
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def travel_minutes(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Free-flow travel time estimate: straight-line distance x detour factor at urban speed."""
    km = haversine_km(lat1, lon1, lat2, lon2)
    if km < 1e-9:
        return 0.0
    return round(km * DETOUR_FACTOR / SPEED_KMH * 60.0 + OVERHEAD_MIN, 2)


def _random_point(rng: np.random.Generator) -> tuple[float, float]:
    return float(rng.uniform(*BBOX["lat"])), float(rng.uniform(*BBOX["lon"]))


# --------------------------------------------------------------------------- generators
def generate_venues(n: int, rng: np.random.Generator, horizon_start_h: int = 18) -> list[Venue]:
    cats = list(CATEGORIES)
    shares = np.array([CATEGORIES[c]["share"] for c in cats])
    # every category appears at least once when n >= number of categories
    chosen = list(cats[:n]) if n < len(cats) else list(cats)
    chosen += list(rng.choice(cats, size=n - len(chosen), p=shares / shares.sum()))
    rng.shuffle(chosen)

    venues = []
    for i, cat in enumerate(chosen):
        cfg = CATEGORIES[cat]
        lat, lon = _random_point(rng)
        lo, hi = cfg["price"]
        open_h, close_h = cfg["hours"]
        # small random variation of closing time (+-1 h) for indoor venues
        if not cfg["outdoor"]:
            close_h += int(rng.integers(-1, 2))
        venues.append(Venue(
            id=i,
            name=f"{cat.capitalize()} {i}",
            category=cat,
            lat=round(lat, 6),
            lon=round(lon, 6),
            outdoor=cfg["outdoor"],
            price=float(round(rng.uniform(lo, hi) / 10) * 10),
            quality=round(float(rng.uniform(0.5, 1.0)), 3),
            open_min=(open_h - horizon_start_h) * 60,
            close_min=(close_h - horizon_start_h) * 60,
            duration_min=cfg["duration"],
        ))
    return venues


def generate_members(n: int, group_type: str, rng: np.random.Generator,
                     budget_mean: float = 700.0) -> list[Member]:
    """Members with homes, budgets and category preferences.

    group_type:
      harmonious  - everyone close to a common taste vector (small noise)
      conflicting - two camps with opposite tastes
      random      - independent uniform preferences
    """
    if group_type not in GROUP_TYPES:
        raise ValueError(f"group_type must be one of {GROUP_TYPES}")
    cats = list(CATEGORIES)
    base = rng.uniform(0.2, 1.0, size=len(cats))

    members = []
    for k in range(n):
        if group_type == "harmonious":
            pref = base + rng.normal(0, 0.1, size=len(cats))
        elif group_type == "conflicting":
            pref = base if k % 2 == 0 else 1.2 - base
            pref = pref + rng.normal(0, 0.1, size=len(cats))
        else:
            pref = rng.uniform(0.0, 1.0, size=len(cats))
        pref = np.clip(pref, 0.0, 1.0)

        lat, lon = _random_point(rng)
        budget = float(round(rng.lognormal(math.log(budget_mean), 0.35) / 50) * 50)
        members.append(Member(
            id=k,
            name=NAMES[k % len(NAMES)] + ("" if k < len(NAMES) else str(k // len(NAMES))),
            lat=round(lat, 6),
            lon=round(lon, 6),
            budget=max(budget, 200.0),
            prefs={c: round(float(x), 3) for c, x in zip(cats, pref)},
        ))
    return members


def generate_instance(n_venues: int = 20, n_members: int = 4, group_type: str = "harmonious",
                      weather: str = "evening_rain", traffic: str = "rush_hour",
                      seed: int = 42) -> Instance:
    rng = np.random.default_rng(seed)
    venues = generate_venues(n_venues, rng)
    members = generate_members(n_members, group_type, rng)
    vv = [[travel_minutes(a.lat, a.lon, b.lat, b.lon) for b in venues] for a in venues]
    hv = [[travel_minutes(m.lat, m.lon, v.lat, v.lon) for v in venues] for m in members]
    return Instance(
        venues=venues,
        members=members,
        horizon_start="18:00",
        horizon_min=360,
        weather_hourly=list(WEATHER_SCENARIOS[weather]),
        traffic_halfhourly=list(TRAFFIC_PROFILES[traffic]),
        venue_travel_min=vv,
        home_travel_min=hv,
        meta=dict(generator="synthetic", seed=seed, group_type=group_type, weather=weather,
                  traffic=traffic, travel_model=f"haversine x {DETOUR_FACTOR} @ {SPEED_KMH} km/h"),
    )


def sample_venues(pool: list[Venue], n: int | None, rng: np.random.Generator) -> list[Venue]:
    """n venues from a real venue pool (all if n is None), every category at least once if possible.

    Ids are renumbered 0..n-1 because the model indexes venues by list position.
    """
    if n is None or n >= len(pool):
        chosen = list(range(len(pool)))
    else:
        by_cat: dict[str, list[int]] = {}
        for i, v in enumerate(pool):
            by_cat.setdefault(v.category, []).append(i)
        cats = sorted(by_cat)
        first = [int(rng.choice(by_cat[c])) for c in rng.permutation(cats)][:n]
        taken = set(first)
        rest = [i for i in range(len(pool)) if i not in taken]
        chosen = first + [int(i) for i in rng.choice(rest, size=n - len(first), replace=False)]
        chosen.sort()
    return [replace(pool[i], id=j) for j, i in enumerate(chosen)]


def instance_from_venues(pool: list[Venue], n_venues: int | None = 20, n_members: int = 4,
                         group_type: str = "harmonious", weather: str = "evening_rain",
                         traffic: str = "rush_hour", seed: int = 42) -> Instance:
    """Like :func:`generate_instance`, but with venues sampled from a real pool (e.g. OSM).

    Members (homes, preferences, budgets) stay synthetic; travel times use the same straight-line
    estimate until the road network (``src/network.py``) replaces the two matrices.
    """
    rng = np.random.default_rng(seed)
    venues = sample_venues(pool, n_venues, rng)
    members = generate_members(n_members, group_type, rng)
    vv = [[travel_minutes(a.lat, a.lon, b.lat, b.lon) for b in venues] for a in venues]
    hv = [[travel_minutes(m.lat, m.lon, v.lat, v.lon) for v in venues] for m in members]
    return Instance(
        venues=venues,
        members=members,
        horizon_start="18:00",
        horizon_min=360,
        weather_hourly=list(WEATHER_SCENARIOS[weather]),
        traffic_halfhourly=list(TRAFFIC_PROFILES[traffic]),
        venue_travel_min=vv,
        home_travel_min=hv,
        meta=dict(generator="osm_venues", seed=seed, group_type=group_type, weather=weather,
                  traffic=traffic, n_pool=len(pool),
                  travel_model=f"haversine x {DETOUR_FACTOR} @ {SPEED_KMH} km/h"),
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--venues", type=int, default=20)
    ap.add_argument("--members", type=int, default=4)
    ap.add_argument("--group", choices=GROUP_TYPES, default="harmonious")
    ap.add_argument("--weather", choices=list(WEATHER_SCENARIOS), default="evening_rain")
    ap.add_argument("--traffic", choices=list(TRAFFIC_PROFILES), default="rush_hour")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data/processed/instance_small.json")
    args = ap.parse_args()

    inst = generate_instance(args.venues, args.members, args.group, args.weather, args.traffic, args.seed)
    inst.to_json(args.out)
    print(f"wrote {args.out}: {len(inst.venues)} venues, {len(inst.members)} members, "
          f"weather={args.weather}, traffic={args.traffic}, group={args.group}")


if __name__ == "__main__":
    main()
