"""
Dhaka Road Network adapter & deterministic connected-subgraph extractor.

Reuses the exact Lab 2 Dhaka OSMnx GraphML network and 30 real Dhaka emergency
resource centers from `backend/graph_loader.py` and `backend/dhaka_landmarks.py`,
enriching each road edge with the 5 required metrics:
  1. Road Distance (length_m)
  2. Traffic Congestion (0-100)
  3. Waterlogging Level (0-100)
  4. Road Damage (0-100) & Blocked flag
  5. Road Safety (0-100, higher = safer)
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

from backend.dhaka_landmarks import DHAKA_LANDMARKS, REAL_DHAKA_RESOURCE_CENTERS
from backend.graph_loader import DhakaRoadNetwork, dhaka_network, haversine_distance

SUBGRAPH_SIZES = (200, 500, 1000, 3000)
SCENARIOS = ("Normal Traffic", "Heavy Traffic", "Heavy Rainfall")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUBGRAPH_CACHE_PATH = os.path.join(ROOT_DIR, "outputs", "cache", "subgraphs_v1.json")

_SUBGRAPH_NODE_CACHE: Dict[int, List[int]] = {}
_SUBGRAPH_OBJ_CACHE: Dict[Tuple[int, str], "RoadSubgraph"] = {}


@dataclass(frozen=True)
class NodeInfo:
    node_id: int
    lat: float
    lng: float


@dataclass(frozen=True)
class EdgeBase:
    u: int
    v: int
    length_m: float
    speed_kph: float
    name: str
    highway: str
    coords: Tuple[Tuple[float, float], ...]
    congestion: float      # 0-100
    waterlogging: float    # 0-100
    damage: float          # 0-100
    safety: float          # 0-100 (higher = safer)
    blocked: bool = False


@dataclass(frozen=True)
class FacilityNode:
    id: str
    name: str
    category_type: str  # Hospital, Fire, Police, Relief
    area: str
    lat: float
    lng: float
    node_id: int


class RoadSubgraph:
    """Lightweight, fast adjacency representation of a Dhaka connected subgraph."""

    def __init__(
        self,
        size_target: int,
        scenario: str,
        nodes: Dict[int, NodeInfo],
        edges: Dict[Tuple[int, int], EdgeBase],
        facilities: List[FacilityNode],
        landmarks: List[Dict[str, Any]],
    ) -> None:
        self.size_target = size_target
        self.scenario = scenario
        self.nodes = nodes
        self.edges = edges
        self.facilities = facilities
        self.landmarks = landmarks

        out_adj: Dict[int, List[int]] = {nid: [] for nid in nodes}
        in_adj: Dict[int, List[int]] = {nid: [] for nid in nodes}
        for (u, v) in edges:
            out_adj[u].append(v)
            in_adj[v].append(u)

        self.out_neighbors: Dict[int, Tuple[int, ...]] = {
            nid: tuple(sorted(nbrs)) for nid, nbrs in out_adj.items()
        }
        self.in_neighbors: Dict[int, Tuple[int, ...]] = {
            nid: tuple(sorted(nbrs)) for nid, nbrs in in_adj.items()
        }

    @property
    def num_nodes(self) -> int:
        return len(self.nodes)

    @property
    def num_edges(self) -> int:
        return len(self.edges)

    def haversine(self, u: int, v: int) -> float:
        nu = self.nodes[u]
        nv = self.nodes[v]
        return haversine_distance(nu.lat, nu.lng, nv.lat, nv.lng)

    def hospitals(self) -> List[FacilityNode]:
        return [f for f in self.facilities if f.category_type == "Hospital"]

    def fire_stations(self) -> List[FacilityNode]:
        return [f for f in self.facilities if f.category_type == "Fire"]

    def pick_default_mission(self, vehicle_type: str = "Ambulance") -> Tuple[int, int, List[int]]:
        """
        Deterministically selects a realistic (start_node, target_node, alternate_targets)
        mission within the subgraph for Ambulance or Fire Brigade routing.
        """
        hospitals = self.hospitals()
        fire_stations = self.fire_stations()

        if vehicle_type == "Fire Brigade" and fire_stations:
            # Dispatch from a fire station to an incident near a central landmark or hospital
            start_node = fire_stations[0].node_id
            candidates = [
                n for n in self.nodes
                if n != start_node and self.haversine(start_node, n) >= 700.0
            ]
            if candidates:
                candidates.sort(
                    key=lambda n: (abs(self.haversine(start_node, n) - 1150.0), n)
                )
                target_node = candidates[0]
            else:
                target_node = hospitals[0].node_id if hospitals else next(iter(self.nodes))
            alts = [h.node_id for h in hospitals if h.node_id != target_node]
            return start_node, target_node, alts

        # Ambulance-to-Hospital routing: pick a realistic Dhaka incident node ~1.1km from target hospital
        if hospitals:
            # Prefer Square or BSMMU as central hospital target
            target_hosp = next((h for h in hospitals if h.id == "RC-SQUARE"), hospitals[0])
            target_node = target_hosp.node_id
            alts = [h.node_id for h in hospitals if h.node_id != target_node]
            candidates = [
                n for n in self.nodes
                if n != target_node and n not in alts and self.haversine(n, target_node) >= 700.0
            ]
            if candidates:
                candidates.sort(
                    key=lambda n: (abs(self.haversine(n, target_node) - 1150.0), n)
                )
                start_node = candidates[0]
            else:
                start_node = max(self.nodes, key=lambda n: self.haversine(n, target_node))
            return start_node, target_node, alts

        ordered = sorted(self.nodes)
        return ordered[0], ordered[-1], []


def get_base_network() -> DhakaRoadNetwork:
    """Loads and returns the singleton Lab 2 DhakaRoadNetwork."""
    if len(dhaka_network.graph.nodes) == 0:
        dhaka_network.load_or_build()
    return dhaka_network


def _deterministic_edge_unit_hash(u: int, v: int, salt: str) -> float:
    """Returns a deterministic float in [0.0, 1.0) seeded by (u, v, salt)."""
    digest = hashlib.blake2b(f"{u}:{v}:{salt}".encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest, "big")
    return val / float(1 << 64)


def _normalize_highway(raw_hw: Any) -> str:
    if isinstance(raw_hw, list):
        raw_hw = raw_hw[0] if raw_hw else "residential"
    return str(raw_hw or "residential").lower()


def _compute_scenario_metrics(
    u: int,
    v: int,
    highway: str,
    scenario: str,
) -> Tuple[float, float, float, float]:
    """
    Computes deterministic baseline (congestion, waterlogging, damage, safety)
    for edge (u, v) under the given scenario profile.
    """
    r_cong = _deterministic_edge_unit_hash(u, v, "cong")
    r_water = _deterministic_edge_unit_hash(u, v, "water")
    r_dmg = _deterministic_edge_unit_hash(u, v, "dmg")
    r_safe = _deterministic_edge_unit_hash(u, v, "safe")

    is_major = any(k in highway for k in ("primary", "trunk", "secondary"))
    is_narrow = any(k in highway for k in ("residential", "living_street", "unclassified", "service"))

    # Base safety: major arteries are better lit/wider; narrow/unclassified roads vary widely
    if is_major:
        base_safety = 72.0 + r_safe * 22.0   # 72-94
    elif is_narrow:
        base_safety = 36.0 + r_safe * 46.0   # 36-82 (includes low-safety alleys!)
    else:
        base_safety = 52.0 + r_safe * 34.0   # 52-86

    if scenario == "Normal Traffic":
        congestion = (20.0 + r_cong * 25.0) if is_major else (10.0 + r_cong * 22.0)
        waterlogging = r_water * 8.0
        damage = (2.0 + r_dmg * 10.0) if is_major else (6.0 + r_dmg * 16.0)
        safety = base_safety
    elif scenario == "Heavy Traffic":
        congestion = (60.0 + r_cong * 30.0) if is_major else (32.0 + r_cong * 34.0)
        waterlogging = r_water * 12.0
        damage = (4.0 + r_dmg * 12.0) if is_major else (8.0 + r_dmg * 18.0)
        safety = max(15.0, base_safety - 5.0)
    elif scenario == "Heavy Rainfall":
        congestion = (40.0 + r_cong * 32.0) if is_major else (25.0 + r_cong * 30.0)
        waterlogging = (28.0 + r_water * 42.0) if is_major else (42.0 + r_water * 46.0)
        damage = (14.0 + r_dmg * 24.0) if is_major else (22.0 + r_dmg * 32.0)
        safety = max(12.0, base_safety - (14.0 + r_water * 12.0))
    else:
        raise ValueError(f"Unknown scenario '{scenario}'. Expected one of {SCENARIOS}.")

    return (
        round(min(100.0, max(0.0, congestion)), 2),
        round(min(100.0, max(0.0, waterlogging)), 2),
        round(min(100.0, max(0.0, damage)), 2),
        round(min(100.0, max(5.0, safety)), 2),
    )


def _load_cached_node_lists() -> None:
    if _SUBGRAPH_NODE_CACHE or not os.path.exists(SUBGRAPH_CACHE_PATH):
        return
    try:
        with open(SUBGRAPH_CACHE_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        for k, v in raw.items():
            _SUBGRAPH_NODE_CACHE[int(k)] = [int(n) for n in v]
    except Exception:
        _SUBGRAPH_NODE_CACHE.clear()


def _save_cached_node_lists() -> None:
    os.makedirs(os.path.dirname(SUBGRAPH_CACHE_PATH), exist_ok=True)
    with open(SUBGRAPH_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump({str(k): v for k, v in sorted(_SUBGRAPH_NODE_CACHE.items())}, f)


def _compute_deterministic_scc_nodes(target_n: int) -> List[int]:
    """
    Extracts an exact, strongly connected subgraph of `target_n` nodes from the
    24,314-node Dhaka road network, seeded around the central BSMMU–Square–Tejgaon FS
    emergency corridor so even N=200 contains real Hospitals and a Fire Station.
    """
    _load_cached_node_lists()
    if target_n in _SUBGRAPH_NODE_CACHE and len(_SUBGRAPH_NODE_CACHE[target_n]) == target_n:
        return _SUBGRAPH_NODE_CACHE[target_n]

    net = get_base_network()
    G = net.graph
    if target_n >= len(G.nodes):
        nodes = sorted(int(n) for n in G.nodes)
        _SUBGRAPH_NODE_CACHE[target_n] = nodes
        _save_cached_node_lists()
        return nodes

    center_map = {
        rc["id"]: net.find_nearest_node(rc["lat"], rc["lng"])
        for rc in REAL_DHAKA_RESOURCE_CENTERS
    }
    core_ids = [
        center_map["RC-BSMMU"],
        center_map["RC-SQUARE"],
        center_map["RC-TEJGAON-FS"],
    ]
    core_nodes: set[int] = set()
    for i in range(len(core_ids)):
        for j in range(i + 1, len(core_ids)):
            core_nodes.update(nx.shortest_path(G, core_ids[i], core_ids[j], weight="length"))
            core_nodes.update(nx.shortest_path(G, core_ids[j], core_ids[i], weight="length"))

    hub = center_map["RC-BSMMU"]
    hub_lat = float(G.nodes[hub]["lat"])
    hub_lng = float(G.nodes[hub]["lng"])

    dist_out = nx.multi_source_dijkstra_path_length(G, core_nodes, weight=lambda u, v, d: 1)
    dist_in = nx.multi_source_dijkstra_path_length(G.reverse(copy=False), core_nodes, weight=lambda u, v, d: 1)

    ranked = sorted(
        G.nodes(),
        key=lambda n: (
            0 if n in core_nodes else 1,
            max(dist_out.get(n, 999999), dist_in.get(n, 999999)),
            haversine_distance(hub_lat, hub_lng, float(G.nodes[n]["lat"]), float(G.nodes[n]["lng"])),
            int(n),
        ),
    )

    # Binary search smallest prefix whose largest SCC has >= target_n nodes
    lo, hi = target_n, min(len(ranked), max(target_n * 3, 600))
    best_scc: Optional[set[int]] = None
    while lo <= hi:
        mid = (lo + hi) // 2
        sub = G.subgraph(ranked[:mid])
        scc = max(nx.strongly_connected_components(sub), key=len)
        if len(scc) >= target_n:
            best_scc = set(scc)
            hi = mid - 1
        else:
            lo = mid + 1

    if best_scc is None:
        best_scc = set(max(nx.strongly_connected_components(G.subgraph(ranked)), key=len))

    nodes_set = set(best_scc)
    # Deterministically prune farthest non-core nodes without breaking strong connectivity
    candidates = sorted(
        nodes_set,
        key=lambda n: (
            0 if n in core_nodes else 1,
            max(dist_out.get(n, 999999), dist_in.get(n, 999999)),
            haversine_distance(hub_lat, hub_lng, float(G.nodes[n]["lat"]), float(G.nodes[n]["lng"])),
            int(n),
        ),
        reverse=True,
    )
    for c in candidates:
        if len(nodes_set) <= target_n:
            break
        if c in core_nodes:
            continue
        nodes_set.remove(c)
        if not nx.is_strongly_connected(G.subgraph(nodes_set)):
            nodes_set.add(c)

    result = sorted(int(n) for n in nodes_set)
    _SUBGRAPH_NODE_CACHE[target_n] = result
    _save_cached_node_lists()
    return result


def extract_connected_subgraph(
    target_nodes: int = 500,
    scenario: str = "Normal Traffic",
) -> RoadSubgraph:
    """
    Returns a strongly connected Dhaka subgraph of `target_nodes` nodes
    with all 5 required road edge metrics initialized for `scenario`.
    """
    cache_key = (target_nodes, scenario)
    if cache_key in _SUBGRAPH_OBJ_CACHE:
        return _SUBGRAPH_OBJ_CACHE[cache_key]

    net = get_base_network()
    G = net.graph
    selected_ids = _compute_deterministic_scc_nodes(target_nodes)
    node_set = set(selected_ids)

    nodes: Dict[int, NodeInfo] = {}
    for nid in selected_ids:
        ndata = G.nodes[nid]
        nodes[nid] = NodeInfo(
            node_id=nid,
            lat=float(ndata["lat"]),
            lng=float(ndata["lng"]),
        )

    sub_nx = G.subgraph(selected_ids)
    edges: Dict[Tuple[int, int], EdgeBase] = {}
    for u, v in sub_nx.edges():
        u_int, v_int = int(u), int(v)
        if u_int == v_int or (u_int, v_int) in edges:
            continue
        edge_dict = sub_nx.get_edge_data(u, v)
        if not edge_dict:
            continue
        # Collapse MultiDiGraph parallel edges to shortest primary edge
        best_k, best_attr = min(
            edge_dict.items(),
            key=lambda kv: float(kv[1].get("length", 100.0)),
        )
        raw_coords = net.extract_edge_coords(u_int, v_int, best_k)
        coords = tuple((round(float(pt[0]), 6), round(float(pt[1]), 6)) for pt in raw_coords)
        hw = _normalize_highway(best_attr.get("highway"))
        cong, water, dmg, safety = _compute_scenario_metrics(u_int, v_int, hw, scenario)
        name = str(best_attr.get("name", "Dhaka Road"))
        if name.startswith("[") and name.endswith("]"):
            name = name.strip("[]").replace("'", "").split(",")[0].strip()
        edges[(u_int, v_int)] = EdgeBase(
            u=u_int,
            v=v_int,
            length_m=round(float(best_attr.get("length", 100.0)), 2),
            speed_kph=round(float(best_attr.get("speed_kph", 35.0)), 1),
            name=name or "Dhaka Road",
            highway=hw,
            coords=coords,
            congestion=cong,
            waterlogging=water,
            damage=dmg,
            safety=safety,
            blocked=False,
        )

    facilities: List[FacilityNode] = []
    for rc in REAL_DHAKA_RESOURCE_CENTERS:
        fnid = int(net.find_nearest_node(rc["lat"], rc["lng"]))
        if fnid in node_set:
            facilities.append(
                FacilityNode(
                    id=rc["id"],
                    name=rc["name"],
                    category_type=rc.get("category_type", "Hospital"),
                    area=rc["area"],
                    lat=float(nodes[fnid].lat),
                    lng=float(nodes[fnid].lng),
                    node_id=fnid,
                )
            )

    landmarks: List[Dict[str, Any]] = []
    for lm in DHAKA_LANDMARKS:
        lnid = int(net.find_nearest_node(lm["lat"], lm["lng"]))
        if lnid in node_set:
            landmarks.append({**lm, "node_id": lnid})

    subgraph = RoadSubgraph(
        size_target=target_nodes,
        scenario=scenario,
        nodes=nodes,
        edges=edges,
        facilities=facilities,
        landmarks=landmarks,
    )
    _SUBGRAPH_OBJ_CACHE[cache_key] = subgraph
    return subgraph
