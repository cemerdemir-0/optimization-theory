"""Problem instance: raw data (minutes, coordinates) and its time-discretized form.

An :class:`Instance` stores everything in physical units (minutes relative to the start of the
planning horizon, TL, coordinates). :func:`discretize` turns it into the slot-based quantities used
by the MILP and the heuristics (see ``docs/model.md`` sections 3 and 4).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

WEATHER_STATES = ("clear", "rain", "storm")
STORM_TRAFFIC_FACTOR = 1.2  # docs/model.md, section 3.1


@dataclass
class Venue:
    id: int
    name: str
    category: str
    lat: float
    lon: float
    outdoor: bool
    price: float  # TL per person
    quality: float  # in [0, 1]
    open_min: int  # opening time, minutes after horizon start (may be negative)
    close_min: int  # closing time, minutes after horizon start (may exceed the horizon)
    duration_min: int  # typical visit duration


@dataclass
class Member:
    id: int
    name: str
    lat: float
    lon: float
    budget: float  # TL for the whole evening
    prefs: dict[str, float]  # category -> preference in [0, 1]


@dataclass
class Instance:
    venues: list[Venue]
    members: list[Member]
    horizon_start: str  # clock time of minute 0, e.g. "18:00"
    horizon_min: int  # length of the planning horizon in minutes
    weather_hourly: list[str]  # one entry per hour of the horizon
    traffic_halfhourly: list[float]  # congestion factor per 30-min departure block
    venue_travel_min: list[list[float]]  # free-flow minutes, venue u -> venue v
    home_travel_min: list[list[float]]  # free-flow minutes, home of member k <-> venue v
    meta: dict = field(default_factory=dict)  # generator settings, seed, group type, ...

    # ------------------------------------------------------------------ helpers
    @property
    def categories(self) -> list[str]:
        return sorted({v.category for v in self.venues})

    def utility_matrix(self) -> np.ndarray:
        """p[k, v] = 10 * r[k, c(v)] * q[v]  (docs/model.md, section 3)."""
        p = np.zeros((len(self.members), len(self.venues)))
        for k, m in enumerate(self.members):
            for j, v in enumerate(self.venues):
                p[k, j] = 10.0 * m.prefs.get(v.category, 0.0) * v.quality
        return p

    # ---------------------------------------------------------------------- I/O
    def to_json(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=1, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def from_json(cls, path: str | Path) -> "Instance":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        raw["venues"] = [Venue(**v) for v in raw["venues"]]
        raw["members"] = [Member(**m) for m in raw["members"]]
        return cls(**raw)


@dataclass
class Discretized:
    """Slot-based view of an instance for a given slot length ``delta`` (minutes).

    Index conventions: t = start/departure slot, u/v = venue index, k = member index.
    Travel arrays have T + 1 departure slots so that a trip leaving exactly at the end of the
    horizon (return home after the last stop) is defined.
    """

    delta: int
    T: int  # number of slots
    dur: np.ndarray  # (V,) visit duration in slots
    weather: list[str]  # (T,) weather per slot
    traffic: np.ndarray  # (T + 1,) congestion factor per departure slot (weather included)
    d: np.ndarray  # (T + 1, V, V) venue -> venue travel slots, FIFO-corrected
    h: np.ndarray  # (T + 1, K, V) home <-> venue travel slots, FIFO-corrected
    admissible: list[list[int]]  # A_v: admissible start slots per venue
    earliest_first: np.ndarray  # (V,) E_v = max_k h[0, k, v]
    p: np.ndarray  # (K, V) utilities
    price: np.ndarray  # (V,)
    budget: np.ndarray  # (K,)
    category: list[str]  # (V,)

    def admissible_at_stop(self, s: int, v: int) -> list[int]:
        """A_{sv}: stop index s is 0-based; the first stop also requires t >= E_v."""
        if s == 0:
            return [t for t in self.admissible[v] if t >= self.earliest_first[v]]
        return self.admissible[v]

    def slot_clock(self, t: int, horizon_start: str = "18:00") -> str:
        hh, mm = map(int, horizon_start.split(":"))
        total = hh * 60 + mm + t * self.delta
        return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def _fifo_correct(travel: np.ndarray) -> np.ndarray:
    """Enforce the FIFO property along axis 0 (departure slot).

    If leaving later would arrive earlier, the traveller can simply wait and leave later, so the
    effective travel time is  d(t) = min_{t' >= t} (t' + raw(t')) - t.
    """
    T1 = travel.shape[0]
    arrival = travel + np.arange(T1).reshape((-1,) + (1,) * (travel.ndim - 1))
    best = np.minimum.accumulate(arrival[::-1], axis=0)[::-1]
    return best - np.arange(T1).reshape((-1,) + (1,) * (travel.ndim - 1))


def discretize(inst: Instance, delta: int = 15) -> Discretized:
    """Turn an instance into slot-based data (docs/model.md, sections 3 and 4)."""
    if inst.horizon_min % delta:
        raise ValueError(f"horizon ({inst.horizon_min} min) is not a multiple of delta={delta}")
    T = inst.horizon_min // delta
    V, K = len(inst.venues), len(inst.members)

    # weather and traffic per slot (slot t covers minutes [t*delta, (t+1)*delta))
    weather = [inst.weather_hourly[min((t * delta) // 60, len(inst.weather_hourly) - 1)] for t in range(T)]
    traffic = np.empty(T + 1)
    for t in range(T + 1):
        block = min((t * delta) // 30, len(inst.traffic_halfhourly) - 1)
        w = weather[min(t, T - 1)]
        traffic[t] = inst.traffic_halfhourly[block] * (STORM_TRAFFIC_FACTOR if w == "storm" else 1.0)

    d0 = np.asarray(inst.venue_travel_min, dtype=float)  # (V, V)
    h0 = np.asarray(inst.home_travel_min, dtype=float)  # (K, V)
    d_raw = np.ceil(traffic[:, None, None] * d0[None] / delta - 1e-9).astype(int)
    h_raw = np.ceil(traffic[:, None, None] * h0[None] / delta - 1e-9).astype(int)
    d = _fifo_correct(d_raw)
    h = _fifo_correct(h_raw)

    dur = np.array([max(1, math.ceil(v.duration_min / delta)) for v in inst.venues])

    admissible: list[list[int]] = []
    for j, v in enumerate(inst.venues):
        slots = []
        for t in range(T - dur[j] + 1):
            occupied = range(t, t + dur[j])
            is_open = v.open_min <= t * delta and (t + dur[j]) * delta <= v.close_min
            weather_ok = (not v.outdoor) or all(weather[tau] == "clear" for tau in occupied)
            if is_open and weather_ok:
                slots.append(t)
        admissible.append(slots)

    return Discretized(
        delta=delta,
        T=T,
        dur=dur,
        weather=weather,
        traffic=traffic,
        d=d,
        h=h,
        admissible=admissible,
        earliest_first=h[0].max(axis=0) if K else np.zeros(V, dtype=int),
        p=inst.utility_matrix(),
        price=np.array([v.price for v in inst.venues]),
        budget=np.array([m.budget for m in inst.members]),
        category=[v.category for v in inst.venues],
    )
