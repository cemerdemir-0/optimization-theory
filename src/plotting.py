"""Visualization of instances and itineraries.

* :func:`route_map` - interactive folium (Leaflet / OpenStreetMap) map for notebooks and the live demo.
* :func:`plot_route` - static matplotlib version of the same picture for paper figures.
* :func:`plot_utilities` - net utility per member (who is happy, who is not).
* :func:`itinerary_table` - the evening as rows (clock times, weather, travel), shared by all of the above.

Functions only build and return figure objects; saving them is the caller's job
(experiments write to ``figures/``, see CLAUDE.md).

Travel legs are drawn as straight lines between coordinates. Once the road network exists
(``src/network.py``), real shortest paths can be passed in via ``paths``.
"""

from __future__ import annotations

from collections.abc import Sequence

import folium
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MaxNLocator

from src.instance import Discretized, Instance
from src.solution import Evaluation, Stop

INDOOR_COLOR = "#2b6cb0"  # blue
OUTDOOR_COLOR = "#2f855a"  # green
ROUTE_COLOR = "#c53030"  # red: the group's shared route
MEMBER_COLORS = ["#6b46c1", "#d69e2e", "#dd6b20", "#319795", "#b83280", "#4a5568",
                 "#2c5282", "#9c4221", "#276749", "#744210", "#553c9a", "#97266d"]
WEATHER_ICON = {"clear": "☀", "rain": "☂", "storm": "⛈"}

LatLon = tuple[float, float]


def member_color(k: int) -> str:
    return MEMBER_COLORS[k % len(MEMBER_COLORS)]


def itinerary_table(inst: Instance, D: Discretized, itinerary: list[Stop]) -> list[dict]:
    """One row per stop: venue, category, start/end clock, weather during the visit, travel to it.

    ``travel_in`` is the shared travel time (minutes) from the previous stop; for the first stop it
    is the longest home -> venue trip of the group (the time when the last member arrives).
    """
    rows = []
    for s, (v, t) in enumerate(itinerary):
        venue = inst.venues[v]
        end = t + int(D.dur[v])
        if s == 0:
            travel_in = int(D.h[t, :, v].max()) * D.delta
        else:
            u, t_u = itinerary[s - 1]
            depart = t_u + int(D.dur[u])
            travel_in = int(D.d[depart, u, v]) * D.delta
        weather = sorted(set(D.weather[t:end]), key=["clear", "rain", "storm"].index)
        rows.append(dict(stop=s + 1, venue=v, name=venue.name, category=str(venue.category),
                         outdoor=venue.outdoor, price=venue.price,
                         start=D.slot_clock(t, inst.horizon_start),
                         end=D.slot_clock(end, inst.horizon_start),
                         weather=weather, travel_in_min=travel_in))
    return rows


def _legs(inst: Instance, itinerary: list[Stop]) -> tuple[list[tuple[LatLon, LatLon]], dict[int, list]]:
    """Shared venue -> venue legs and, per member, the home -> first and last -> home legs."""
    pts = [(inst.venues[v].lat, inst.venues[v].lon) for v, _ in itinerary]
    shared = list(zip(pts[:-1], pts[1:]))
    personal = {}
    for k, m in enumerate(inst.members):
        home = (m.lat, m.lon)
        personal[k] = [(home, pts[0]), (pts[-1], home)] if pts else []
    return shared, personal


def route_map(inst: Instance, D: Discretized, itinerary: list[Stop],
              evaluation: Evaluation | None = None, show_all_venues: bool = True,
              paths: dict[tuple[int, int], Sequence[LatLon]] | None = None,
              tiles: str = "OpenStreetMap") -> folium.Map:
    """Interactive map: homes, venues (indoor blue / outdoor green), the chosen route with stop times.

    paths: optional real road geometry per shared leg, keyed by (u, v) venue indices; straight
    lines are used where it is missing.
    """
    lats = [v.lat for v in inst.venues] + [m.lat for m in inst.members]
    lons = [v.lon for v in inst.venues] + [m.lon for m in inst.members]
    fmap = folium.Map(tiles=tiles, control_scale=True)
    fmap.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]], padding=(20, 20))

    chosen = {v for v, _ in itinerary}
    if show_all_venues:
        layer = folium.FeatureGroup(name="Candidate venues")
        for j, v in enumerate(inst.venues):
            if j in chosen:
                continue
            color = OUTDOOR_COLOR if v.outdoor else INDOOR_COLOR
            folium.CircleMarker(
                (v.lat, v.lon), radius=4, color=color, fill=True, fill_opacity=0.5, weight=1,
                tooltip=f"{v.name} ({v.category}, {'outdoor' if v.outdoor else 'indoor'}, {v.price:.0f} TL)",
            ).add_to(layer)
        layer.add_to(fmap)

    # personal legs (dashed, member color) and homes
    shared, personal = _legs(inst, itinerary)
    homes = folium.FeatureGroup(name="Members")
    for k, m in enumerate(inst.members):
        color = member_color(k)
        for a, b in personal[k]:
            folium.PolyLine([a, b], color=color, weight=2, opacity=0.7, dash_array="6 6").add_to(homes)
        label = m.name
        if evaluation is not None and evaluation.utilities is not None:
            label += f" · utility {evaluation.utilities[k]:.2f}"
        label += f" · budget {m.budget:.0f} TL"
        folium.Marker((m.lat, m.lon), tooltip=label,
                      icon=folium.Icon(color="lightgray", icon_color=color, icon="home", prefix="fa")
                      ).add_to(homes)
    homes.add_to(fmap)

    # shared route (solid) and numbered stops
    route = folium.FeatureGroup(name="Itinerary")
    for s, (a, b) in enumerate(shared):
        key = (itinerary[s][0], itinerary[s + 1][0])
        line = list(paths[key]) if paths and key in paths else [a, b]
        folium.PolyLine(line, color=ROUTE_COLOR, weight=5, opacity=0.9).add_to(route)
    for row in itinerary_table(inst, D, itinerary):
        v = inst.venues[row["venue"]]
        color = OUTDOOR_COLOR if v.outdoor else INDOOR_COLOR
        weather = " ".join(WEATHER_ICON[w] for w in row["weather"])
        html = (f"<b>{row['stop']}. {v.name}</b><br>{row['start']}–{row['end']} {weather}<br>"
                f"{v.category}, {'outdoor' if v.outdoor else 'indoor'}, {v.price:.0f} TL/person")
        icon = folium.DivIcon(html=(
            f'<div style="background:{color};color:white;border:2px solid {ROUTE_COLOR};'
            f'border-radius:50%;width:26px;height:26px;line-height:22px;text-align:center;'
            f'font-weight:bold;font-size:13px;margin:-13px 0 0 -13px">{row["stop"]}</div>'))
        folium.Marker((v.lat, v.lon), icon=icon, tooltip=folium.Tooltip(html),
                      popup=folium.Popup(html, max_width=250)).add_to(route)
    route.add_to(fmap)

    folium.LayerControl(collapsed=True).add_to(fmap)
    return fmap


def plot_route(inst: Instance, D: Discretized, itinerary: list[Stop], ax: plt.Axes | None = None,
               title: str | None = None, show_all_venues: bool = True) -> plt.Axes:
    """Static version of :func:`route_map` for the paper (longitude/latitude axes, no tiles)."""
    if ax is None:
        _, ax = plt.subplots(figsize=(6.5, 3.6))
    chosen = {v for v, _ in itinerary}
    if show_all_venues:
        for outdoor, color, label in ((False, INDOOR_COLOR, "indoor venue"), (True, OUTDOOR_COLOR, "outdoor venue")):
            pts = [(v.lon, v.lat) for j, v in enumerate(inst.venues) if v.outdoor == outdoor and j not in chosen]
            if pts:
                xs, ys = zip(*pts)
                ax.scatter(xs, ys, s=12, c=color, alpha=0.35, label=label, zorder=1)

    shared, personal = _legs(inst, itinerary)
    for k, m in enumerate(inst.members):
        color = member_color(k)
        for (a, b) in personal[k]:
            ax.plot([a[1], b[1]], [a[0], b[0]], ls="--", lw=1, color=color, alpha=0.7, zorder=2)
        ax.scatter(m.lon, m.lat, marker="^", s=60, c=color, edgecolors="black", linewidths=0.5,
                   label=m.name, zorder=4)
    for a, b in shared:
        ax.annotate("", xy=(b[1], b[0]), xytext=(a[1], a[0]), zorder=3,
                    arrowprops=dict(arrowstyle="-|>", color=ROUTE_COLOR, lw=2.2))
    for row in itinerary_table(inst, D, itinerary):
        v = inst.venues[row["venue"]]
        ax.scatter(v.lon, v.lat, s=260, c=OUTDOOR_COLOR if v.outdoor else INDOOR_COLOR,
                   edgecolors=ROUTE_COLOR, linewidths=2, zorder=5)
        ax.text(v.lon, v.lat, str(row["stop"]), color="white", ha="center", va="center",
                fontsize=9, fontweight="bold", zorder=6)
        # label on the side facing away from the nearest other stop, so it covers neither marker nor label
        others = [inst.venues[u] for u in chosen if u != row["venue"]]
        nearest = min(others, key=lambda o: np.hypot(o.lat - v.lat, o.lon - v.lon), default=v)
        ax.annotate(f"{v.category} {row['start']}–{row['end']}", (v.lon, v.lat),
                    xytext=(9, 7 if v.lat >= nearest.lat else -14),
                    textcoords="offset points", fontsize=7, zorder=6,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.8))

    ax.xaxis.set_major_locator(MaxNLocator(4))
    ax.yaxis.set_major_locator(MaxNLocator(4))
    ax.tick_params(labelsize=7)
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_aspect(1 / np.cos(np.radians(np.mean([v.lat for v in inst.venues]))))
    ax.legend(fontsize=6, loc="best", framealpha=0.8)
    if title:
        ax.set_title(title, fontsize=10)
    return ax


def plot_utilities(evaluation: Evaluation, member_names: Sequence[str] | None = None,
                   ax: plt.Axes | None = None, title: str | None = None) -> plt.Axes:
    """Bar chart of the net utility U_k per member; the dashed line marks the least happy member."""
    if evaluation.utilities is None:
        raise ValueError("evaluation has no utilities (infeasible itinerary?)")
    U = np.asarray(evaluation.utilities)
    names = list(member_names) if member_names is not None else [f"member {k}" for k in range(len(U))]
    if ax is None:
        _, ax = plt.subplots(figsize=(4, 2.8))
    ax.bar(names, U, color=[member_color(k) for k in range(len(U))])
    ax.axhline(U.min(), ls="--", lw=1, color="black", label=f"min {U.min():.2f}")
    ax.axhline(U.mean(), ls=":", lw=1, color="gray", label=f"mean {U.mean():.2f}")
    ax.set_ylabel("net utility $U_k$")
    ax.tick_params(axis="x", labelrotation=30, labelsize=7)
    ax.legend(fontsize=7)
    if title:
        ax.set_title(title, fontsize=10)
    return ax


# --------------------------------------------------------------------------- time simulation
WEATHER_STYLE = {"clear": ("#ecc94b", "clear"), "rain": ("#718096", "rain"), "storm": ("#2d3748", "storm")}


def _along(line: Sequence[LatLon], frac: float) -> LatLon:
    """Point at fraction ``frac`` (0..1) of the length of a polyline (planar approximation)."""
    if len(line) == 1 or frac <= 0:
        return tuple(line[0])
    if frac >= 1:
        return tuple(line[-1])
    seg = [float(np.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(line[:-1], line[1:])]
    total = sum(seg)
    if total == 0:
        return tuple(line[0])
    target, acc = frac * total, 0.0
    for (a, b), length in zip(zip(line[:-1], line[1:]), seg):
        if acc + length >= target and length > 0:
            f = (target - acc) / length
            return (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))
        acc += length
    return tuple(line[-1])


def member_positions(inst: Instance, D: Discretized, itinerary: list[Stop], minute: float,
                     paths: dict[tuple[int, int], Sequence[LatLon]] | None = None) -> list[LatLon]:
    """Where every member is ``minute`` minutes after the start of the horizon.

    Members leave home just in time to reach the first stop at its start slot, stay at each venue for
    the visit, travel together between stops (along ``paths`` if given) and leave for home when the last
    visit ends. Travel times are the model's slot-based times (including congestion).
    """
    delta = D.delta
    pts = [(inst.venues[v].lat, inst.venues[v].lon) for v, _ in itinerary]
    v0, t0 = itinerary[0]
    vl, tl = itinerary[-1]
    end_last = (tl + int(D.dur[vl])) * delta
    out = []
    for k, m in enumerate(inst.members):
        home = (m.lat, m.lon)
        arrive_first = t0 * delta
        leave_home = arrive_first - int(D.h[t0, k, v0]) * delta
        back_home = end_last + int(D.h[tl + int(D.dur[vl]), k, vl]) * delta
        if minute <= leave_home:
            pos = home
        elif minute < arrive_first:
            pos = _along([home, pts[0]], (minute - leave_home) / (arrive_first - leave_home))
        elif minute >= back_home:
            pos = home
        elif minute >= end_last:
            pos = _along([pts[-1], home], (minute - end_last) / (back_home - end_last))
        else:
            pos = pts[-1]
            for s, (v, t) in enumerate(itinerary):
                start, end = t * delta, (t + int(D.dur[v])) * delta
                if start <= minute < end:
                    pos = pts[s]
                    break
                if s + 1 < len(itinerary):
                    u_next, t_next = itinerary[s + 1]
                    arrive = end + int(D.d[t + int(D.dur[v]), v, u_next]) * delta
                    if end <= minute < t_next * delta:
                        key = (v, u_next)
                        line = list(paths[key]) if paths and key in paths else [pts[s], pts[s + 1]]
                        frac = 1.0 if arrive == end else min(1.0, (minute - end) / (arrive - end))
                        pos = _along(line, frac)
                        break
        out.append((float(pos[0]), float(pos[1])))
    return out


def timeline_map(inst: Instance, D: Discretized, itinerary: list[Stop], step_min: int = 5,
                 paths: dict[tuple[int, int], Sequence[LatLon]] | None = None,
                 date: str = "2026-12-12") -> folium.Map:
    """Route map with a time slider that plays the evening (members moving, hourly weather badge)."""
    from folium.plugins import TimestampedGeoJson

    fmap = route_map(inst, D, itinerary, show_all_venues=False, paths=paths)
    hh, mm = map(int, inst.horizon_start.split(":"))
    lat0 = max(max(v.lat for v in inst.venues), max(m.lat for m in inst.members))
    lon0 = min(min(v.lon for v in inst.venues), min(m.lon for m in inst.members))
    features = []
    for minute in range(0, D.T * D.delta + 1, step_min):
        total = hh * 60 + mm + minute
        stamp = f"{date}T{(total // 60) % 24:02d}:{total % 60:02d}:00" if total < 24 * 60 else f"{date}T23:59:59"
        for k, (lat, lon) in enumerate(member_positions(inst, D, itinerary, minute, paths)):
            features.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
                             "properties": {"time": stamp, "popup": inst.members[k].name, "icon": "circle",
                                            "iconstyle": {"fillColor": member_color(k), "fillOpacity": 1,
                                                          "stroke": True, "color": "black", "weight": 1,
                                                          "radius": 7}}})
        w = D.weather[min(minute // D.delta, D.T - 1)]
        color, label = WEATHER_STYLE[w]
        features.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon0, lat0]},
                         "properties": {"time": stamp, "popup": f"weather: {label}", "icon": "circle",
                                        "iconstyle": {"fillColor": color, "fillOpacity": 0.9, "stroke": True,
                                                      "color": "black", "weight": 1, "radius": 14}}})
    TimestampedGeoJson({"type": "FeatureCollection", "features": features}, period=f"PT{step_min}M",
                       duration=f"PT{step_min}M", add_last_point=False, auto_play=False, loop=False,
                       max_speed=10, transition_time=200, date_options="HH:mm").add_to(fmap)
    return fmap
