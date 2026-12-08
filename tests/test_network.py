"""Road-network travel times, tested offline on small hand-made graphs (no download)."""
import networkx as nx
import numpy as np
import pytest

from src.generator import OVERHEAD_MIN, generate_instance
from src.heuristics import simulated_annealing
from src.instance import discretize
from src.network import RoadNetwork, route_paths, travel_matrices, with_road_times
from src.solution import evaluate


def grid_graph(n=6, seed=0, lat0=36.86, lon0=30.60, step=0.02):
    """n x n street grid over the study area, random travel times, some one-way streets."""
    rng = np.random.default_rng(seed)
    G = nx.MultiDiGraph()
    for i in range(n):
        for j in range(n):
            G.add_node(i * n + j, y=lat0 + i * step * 0.4, x=lon0 + j * step)
    for i in range(n):
        for j in range(n):
            a = i * n + j
            for b in ([a + 1] if j < n - 1 else []) + ([a + n] if i < n - 1 else []):
                G.add_edge(a, b, travel_time=float(rng.uniform(30, 300)))
                if rng.random() < 0.8:  # 20 % one-way streets
                    G.add_edge(b, a, travel_time=float(rng.uniform(30, 300)))
    return G


def test_dijkstra_matches_networkx():
    G = grid_graph()
    net = RoadNetwork(G)
    idx = np.arange(len(net.nodes))
    got = net.seconds(idx, idx)
    for s in range(0, len(net.nodes), 5):
        ref = nx.single_source_dijkstra_path_length(net.G, net.nodes[s], weight="travel_time")
        for t, d in ref.items():
            assert got[s, net.index[t]] == pytest.approx(d)


def test_parallel_edges_use_fastest():
    G = nx.MultiDiGraph()
    G.add_node(0, y=36.9, x=30.7)
    G.add_node(1, y=36.9, x=30.71)
    G.add_edge(0, 1, travel_time=100.0)
    G.add_edge(0, 1, travel_time=40.0)
    G.add_edge(1, 0, travel_time=70.0)
    net = RoadNetwork(G)
    s = net.seconds(np.array([net.index[0]]), np.array([net.index[1]]))
    assert s[0, 0] == pytest.approx(40.0)


def test_unreachable_part_is_removed():
    G = grid_graph(4)
    G.add_node("island", y=36.9, x=30.7)
    G.add_edge("island", 0, travel_time=10.0)  # can leave but never come back
    net = RoadNetwork(G)
    assert "island" not in net.index
    assert np.isfinite(net.seconds(np.arange(len(net.nodes)), np.arange(len(net.nodes)))).all()


def test_nearest_node():
    net = RoadNetwork(grid_graph())
    for i in (0, 7, 20):
        lat, lon = net.lat[i] + 1e-4, net.lon[i] - 1e-4
        assert net.nearest([(lat, lon)])[0] == i


def test_path_follows_edges_and_has_shortest_length():
    net = RoadNetwork(grid_graph())
    s, t = 0, len(net.nodes) - 1
    pts = net.path(s, t)
    assert pts[0] == (net.lat[s], net.lon[s]) and pts[-1] == (net.lat[t], net.lon[t])
    coord = {(net.lat[i], net.lon[i]): i for i in range(len(net.nodes))}
    seq = [coord[p] for p in pts]
    length = sum(net.matrix[a, b] for a, b in zip(seq, seq[1:]))
    assert length == pytest.approx(net.seconds(np.array([s]), np.array([t]))[0, 0])


def test_travel_matrices_conventions():
    inst = generate_instance(12, 3, seed=1)
    net = RoadNetwork(grid_graph(8, step=0.03))
    vv, hv = map(np.array, travel_matrices(net, inst, time_factor=1.0))
    assert vv.shape == (12, 12) and hv.shape == (3, 12)
    assert np.allclose(np.diag(vv), 0.0)
    vn = net.nearest([(v.lat, v.lon) for v in inst.venues])
    hn = net.nearest([(m.lat, m.lon) for m in inst.members])
    sec = net.seconds(vn, vn)
    for a in range(12):
        for b in range(12):
            if a != b:  # directed, overhead added
                assert vv[a, b] == pytest.approx(round(sec[a, b] / 60 + OVERHEAD_MIN, 2))
    out, back = net.seconds(hn, vn), net.seconds(vn, hn).T
    assert np.allclose(hv, np.round((out + back) / 2 / 60 + OVERHEAD_MIN, 2))


def test_with_road_times_keeps_original_and_is_solvable():
    inst = generate_instance(15, 4, weather="all_rain", seed=2)
    road = with_road_times(inst, RoadNetwork(grid_graph(8, step=0.03)))
    assert road.venue_travel_min != inst.venue_travel_min
    assert "Dijkstra" in road.meta["travel_model"] and "haversine" in inst.meta["travel_model"]
    D = discretize(road)
    res = simulated_annealing(D, S=3, n_iter=3000)
    assert evaluate(D, res.itinerary, max_stops=3).feasible
    paths = route_paths(RoadNetwork(grid_graph(8, step=0.03)), road, res.itinerary)
    assert len(paths) == len(res.itinerary) - 1


def test_time_factor_scales_driving_time_only():
    inst = generate_instance(10, 2, seed=3)
    net = RoadNetwork(grid_graph(8, step=0.03))
    vv1, hv1 = map(np.array, travel_matrices(net, inst, time_factor=1.0))
    vv2, hv2 = map(np.array, travel_matrices(net, inst, time_factor=2.0))
    off = ~np.eye(10, dtype=bool)
    # minutes = factor * driving + overhead, so (vv2 - O) = 2 (vv1 - O) up to rounding
    assert np.allclose(vv2[off] - OVERHEAD_MIN, 2 * (vv1[off] - OVERHEAD_MIN), atol=0.02)
    assert np.allclose(hv2 - OVERHEAD_MIN, 2 * (hv1 - OVERHEAD_MIN), atol=0.02)
    assert np.allclose(np.diag(vv2), 0.0)
