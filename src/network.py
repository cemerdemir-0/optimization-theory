"""Travel times on the real Antalya road network (OpenStreetMap drive graph + Dijkstra).

Replaces the straight-line estimate of ``src/generator.py`` (``travel_minutes``) by shortest-path
travel times: every venue and home is snapped to its nearest road node, and Dijkstra
(``scipy.sparse.csgraph.dijkstra``) is run on edge travel times from osmnx (free-flow speed from the
``maxspeed`` tag or the road type). Time-of-day congestion is applied later, in
:func:`src.instance.discretize`, exactly as before (docs/model.md, section 3.1).

Conventions (kept identical to the straight-line model so results stay comparable):

* ``OVERHEAD_MIN`` minutes are added to every trip between two different places (parking, walking).
* venue -> venue times are **directed** (one-way streets); home <-> venue times are the **mean of
  both directions**, because the model uses one matrix h_kv for both legs.
* Only the largest strongly connected component of the graph is used, so every node can reach
  every other node.
* **Speed calibration.** osmnx speeds come from speed limits (residential 45, primary 70, trunk
  81 km/h); on Antalya the fastest paths then imply a median of ~57 km/h, unrealistic for evening city
  driving (signals, junctions are not modelled). All road times are multiplied by
  ``ROAD_TIME_FACTOR`` = 1.9 so the median implied speed matches the 30 km/h of the straight-line
  model (D10); relative speeds of road types are kept. The measured detour ratio (road / straight-line
  distance, median 1.26) confirms the 1.3 of the straight-line model. See docs/decisions.md D16.

Usage (needs internet once; the graph is cached in ``data/raw/``, which is git-ignored):
    python -m src.network --check
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from src.generator import OVERHEAD_MIN
from src.instance import Instance
from src.osm_venues import VENUE_BBOX

GRAPH_PATH = Path("data/raw/antalya_drive.graphml")
ROAD_TIME_FACTOR = 1.9  # speed-limit times -> realistic urban times (calibrated, see module doc)
BBOX_MARGIN_DEG = 0.02  # download a bit more than the study box so paths near the edge are not cut

LatLon = tuple[float, float]


class RoadNetwork:
    """Drive graph with an index for nearest-node lookup and sparse-matrix Dijkstra."""

    def __init__(self, G: nx.MultiDiGraph, weight: str = "travel_time"):
        G = _largest_strong_component(G)
        self.G = G
        self.nodes = list(G.nodes)
        self.index = {n: i for i, n in enumerate(self.nodes)}
        self.lat = np.array([G.nodes[n]["y"] for n in self.nodes], dtype=float)
        self.lon = np.array([G.nodes[n]["x"] for n in self.nodes], dtype=float)

        # parallel edges: keep the fastest one
        best: dict[tuple[int, int], float] = {}
        for u, v, data in G.edges(data=True):
            key = (self.index[u], self.index[v])
            w = float(data[weight])
            if key not in best or w < best[key]:
                best[key] = w
        rows, cols = zip(*best) if best else ((), ())
        self.matrix = csr_matrix((list(best.values()), (rows, cols)), shape=(len(self.nodes),) * 2)

    def nearest(self, points: Sequence[LatLon]) -> np.ndarray:
        """Index of the nearest graph node for each (lat, lon) point (haversine distance)."""
        out = np.empty(len(points), dtype=int)
        lat_r, lon_r = np.radians(self.lat), np.radians(self.lon)
        for i, (lat, lon) in enumerate(points):
            p, l = np.radians(lat), np.radians(lon)
            a = np.sin((lat_r - p) / 2) ** 2 + np.cos(p) * np.cos(lat_r) * np.sin((lon_r - l) / 2) ** 2
            out[i] = int(np.argmin(a))
        return out

    def seconds(self, sources: np.ndarray, targets: np.ndarray) -> np.ndarray:
        """Shortest-path travel time in seconds, shape (len(sources), len(targets))."""
        uniq, inv = np.unique(sources, return_inverse=True)
        dist = dijkstra(self.matrix, directed=True, indices=uniq)
        return dist[inv][:, targets]

    def path(self, source: int, target: int) -> list[LatLon]:
        """Coordinates of the shortest path between two node indices (for drawing)."""
        _, pred = dijkstra(self.matrix, directed=True, indices=source, return_predecessors=True)
        seq = [target]
        while seq[-1] != source:
            prev = pred[seq[-1]]
            if prev < 0:
                raise ValueError("target not reachable")
            seq.append(prev)
        return [(float(self.lat[i]), float(self.lon[i])) for i in reversed(seq)]


def _largest_strong_component(G: nx.MultiDiGraph) -> nx.MultiDiGraph:
    if G.number_of_nodes() == 0:
        raise ValueError("empty road graph")
    nodes = max(nx.strongly_connected_components(G), key=len)
    return G.subgraph(nodes).copy()


def _trip_minutes(seconds: np.ndarray, same_place: np.ndarray, time_factor: float) -> np.ndarray:
    minutes = time_factor * seconds / 60.0 + OVERHEAD_MIN
    return np.round(np.where(same_place, 0.0, minutes), 2)


def travel_matrices(net: RoadNetwork, inst: Instance, time_factor: float = ROAD_TIME_FACTOR
                    ) -> tuple[list[list[float]], list[list[float]]]:
    """(venue -> venue, home <-> venue) free-flow minutes on the road network."""
    vn = net.nearest([(v.lat, v.lon) for v in inst.venues])
    hn = net.nearest([(m.lat, m.lon) for m in inst.members])
    vv = _trip_minutes(net.seconds(vn, vn), np.equal.outer(np.arange(len(vn)), np.arange(len(vn))), time_factor)
    h_out, h_in = net.seconds(hn, vn), net.seconds(vn, hn).T
    hv = _trip_minutes((h_out + h_in) / 2.0, np.zeros_like(h_out, dtype=bool), time_factor)
    if not (np.isfinite(vv).all() and np.isfinite(hv).all()):
        raise ValueError("some places are not connected on the road graph")
    return vv.tolist(), hv.tolist()


def with_road_times(inst: Instance, net: RoadNetwork, time_factor: float = ROAD_TIME_FACTOR) -> Instance:
    """Copy of ``inst`` whose two travel-time matrices come from the road network."""
    vv, hv = travel_matrices(net, inst, time_factor)
    meta = {**inst.meta, "travel_model": f"OSM drive network, Dijkstra on travel time x {time_factor}"}
    return replace(inst, venue_travel_min=vv, home_travel_min=hv, meta=meta)


def route_paths(net: RoadNetwork, inst: Instance, itinerary: Sequence[tuple[int, int]]
                ) -> dict[tuple[int, int], list[LatLon]]:
    """Road geometry of every shared leg, in the format of ``src.plotting.route_map(paths=...)``."""
    vn = net.nearest([(inst.venues[v].lat, inst.venues[v].lon) for v, _ in itinerary])
    return {(itinerary[s][0], itinerary[s + 1][0]): net.path(int(vn[s]), int(vn[s + 1]))
            for s in range(len(itinerary) - 1)}


def load_network(path: Path = GRAPH_PATH, bbox: dict = VENUE_BBOX, download: bool = True) -> RoadNetwork:
    """Road network from the cached GraphML file, downloading it first if needed (internet)."""
    import osmnx as ox

    if not path.exists():
        if not download:
            raise FileNotFoundError(f"{path} missing; run `python -m src.network --check` once")
        ox.settings.use_cache = True
        ox.settings.cache_folder = "cache/osmnx"
        ox.settings.overpass_rate_limit = False  # the /status endpoint is often down even when queries work
        ox.settings.requests_timeout = 300
        (south, north), (west, east) = bbox["lat"], bbox["lon"]
        m = BBOX_MARGIN_DEG
        G = ox.graph_from_bbox((west - m, south - m, east + m, north + m), network_type="drive")
        G = ox.add_edge_travel_times(ox.add_edge_speeds(G))
        path.parent.mkdir(parents=True, exist_ok=True)
        ox.save_graphml(G, path)
    return RoadNetwork(ox.load_graphml(path))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="download/load the graph and compare with straight-line times")
    args = ap.parse_args()
    net = load_network()
    print(f"road graph: {len(net.nodes)} nodes, {net.matrix.nnz} edges")
    if args.check:
        from src.generator import generate_instance

        inst = generate_instance(30, 4, seed=0)
        road = with_road_times(inst, net)
        a, b = np.array(inst.venue_travel_min), np.array(road.venue_travel_min)
        off = ~np.eye(len(a), dtype=bool)
        print(f"venue->venue minutes: straight-line mean {a[off].mean():.1f}, road mean {b[off].mean():.1f}, "
              f"ratio road/straight median {np.median(b[off] / a[off]):.2f}")


if __name__ == "__main__":
    main()
