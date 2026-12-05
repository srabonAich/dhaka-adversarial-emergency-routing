import os
import math
import logging
from typing import Dict, List, Tuple, Optional, Any
import networkx as nx
from scipy.spatial import KDTree
import numpy as np
import osmnx as ox

logger = logging.getLogger("graph_loader")
logging.basicConfig(level=logging.INFO)

GRAPH_FILE = os.path.join(os.path.dirname(__file__), "dhaka_emergency_network.graphml")

# Bounding box for Dhaka City emergency zone (covers all 30 centers and key arteries)
# west=90.340, south=23.710, east=90.440, north=23.865
BBOX_WEST = 90.340
BBOX_SOUTH = 23.710
BBOX_EAST = 90.440
BBOX_NORTH = 23.865

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance in meters."""
    R = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c

class DhakaRoadNetwork:
    def __init__(self):
        self.graph: nx.MultiDiGraph = nx.MultiDiGraph()
        self.kdtree: Optional[KDTree] = None
        self.node_ids: List[int] = []
        self.node_coords: np.ndarray = np.empty((0, 2))
        self.active_constraints: Dict[Tuple[int, int], Dict[str, Any]] = {}
        self.hazard_zones: List[Dict[str, Any]] = []

    def load_or_build(self) -> None:
        """Loads cached graphml or downloads real Dhaka drive network from OSMnx."""
        need_download = True

        if os.path.exists(GRAPH_FILE):
            try:
                logger.info(f"Loading cached real Dhaka road graph from {GRAPH_FILE}...")
                g_loaded = ox.load_graphml(GRAPH_FILE)
                if len(g_loaded.nodes) >= 5000:
                    lats = [float(d.get('y', 0)) for _, d in g_loaded.nodes(data=True)]
                    if min(lats) <= 23.73 and max(lats) >= 23.85:
                        self.graph = g_loaded
                        need_download = False
                        logger.info(f"Verified cached Dhaka graph with {len(self.graph.nodes)} nodes and {len(self.graph.edges)} edges.")
                    else:
                        logger.warning("Cached graph does not cover full Dhaka emergency bounding box (23.71 to 23.865). Rebuilding.")
                else:
                    logger.warning(f"Cached graph has only {len(g_loaded.nodes)} nodes (< 5000 required). Rebuilding.")
            except Exception as e:
                logger.warning(f"Failed to load cached graph: {e}. Rebuilding from OSMnx.")

        if need_download:
            logger.info("Downloading real Dhaka road network from OSMnx (drive)...")
            ox.settings.timeout = 120
            try:
                # OSMnx v2 tuple: (west, south, east, north)
                g_osm = ox.graph_from_bbox(
                    bbox=(BBOX_WEST, BBOX_SOUTH, BBOX_EAST, BBOX_NORTH),
                    network_type="drive",
                    simplify=True
                )
            except TypeError:
                # OSMnx v1 signature: north, south, east, west
                g_osm = ox.graph_from_bbox(
                    BBOX_NORTH, BBOX_SOUTH, BBOX_EAST, BBOX_WEST,
                    network_type="drive",
                    simplify=True
                )

            # Retain largest strongly connected component so every node can reach every other
            largest_scc = max(nx.strongly_connected_components(g_osm), key=len)
            subgraph = g_osm.subgraph(largest_scc).copy()
            self.graph = subgraph

            logger.info(f"Saving {len(self.graph.nodes)} nodes and {len(self.graph.edges)} edges to {GRAPH_FILE}...")
            ox.save_graphml(self.graph, GRAPH_FILE)

        # Standardize node attributes
        for n, data in self.graph.nodes(data=True):
            lat = float(data.get('y', data.get('lat', 23.77)))
            lng = float(data.get('x', data.get('lng', 90.39)))
            data['lat'] = lat
            data['lng'] = lng
            data['y'] = lat
            data['x'] = lng

        # Standardize edge attributes
        for u, v, k, data in self.graph.edges(keys=True, data=True):
            length = float(data.get('length', 100.0))
            maxspeed = data.get('maxspeed', 35.0)
            if isinstance(maxspeed, list):
                maxspeed = maxspeed[0]
            try:
                speed_kph = float(str(maxspeed).split()[0])
            except Exception:
                speed_kph = 35.0
            speed_kph = max(15.0, min(80.0, speed_kph))

            time_sec = length / (speed_kph * 1000.0 / 3600.0)
            data['length'] = length
            data['speed_kph'] = speed_kph
            data['free_flow_time'] = time_sec
            data['traffic_factor'] = 1.0
            data['blocked'] = False
            data['hazard_zone'] = False
            data['name'] = str(data.get('name', 'Dhaka Street'))

        self._rebuild_spatial_index()
        logger.info(f"Dhaka Road Network initialized with {len(self.graph.nodes)} nodes.")

    def _rebuild_spatial_index(self) -> None:
        """Builds KDTree index for sub-millisecond nearest-node queries."""
        self.node_ids = list(self.graph.nodes())
        coords = []
        for nid in self.node_ids:
            node = self.graph.nodes[nid]
            coords.append([node['lat'], node['lng']])
        self.node_coords = np.array(coords)
        if len(self.node_coords) > 0:
            self.kdtree = KDTree(self.node_coords)

    def find_nearest_node(self, lat: float, lng: float) -> int:
        """Returns the node_id closest to the specified lat/lng in O(log N) time."""
        if self.kdtree is None or len(self.node_ids) == 0:
            self.load_or_build()
        if self.kdtree is None or len(self.node_ids) == 0:
            return list(self.graph.nodes())[0] if len(self.graph.nodes) > 0 else 0
        _, idx = self.kdtree.query([lat, lng])
        return self.node_ids[idx]

    def find_nearest_edge(self, lat: float, lng: float) -> Tuple[int, int, int]:
        """Snaps lat/lng to the nearest road edge (u, v, key)."""
        try:
            return ox.distance.nearest_edges(self.graph, X=lng, Y=lat)
        except Exception:
            # Fallback using KDTree nearest node
            u = self.find_nearest_node(lat, lng)
            out_edges = list(self.graph.out_edges(u, keys=True))
            if out_edges:
                return out_edges[0]
            in_edges = list(self.graph.in_edges(u, keys=True))
            if in_edges:
                return in_edges[0]
            return (u, u, 0)

    def extract_edge_coords(self, u: int, v: int, k: int = 0) -> List[List[float]]:
        """Extracts the true curving street coordinates for edge (u, v, k) as [[lat, lng], ...]."""
        edge_data = self.graph.get_edge_data(u, v)
        if edge_data is None:
            u_node = self.graph.nodes.get(u, {'lat': 23.77, 'lng': 90.39})
            v_node = self.graph.nodes.get(v, {'lat': 23.77, 'lng': 90.39})
            return [[float(u_node['lat']), float(u_node['lng'])], [float(v_node['lat']), float(v_node['lng'])]]

        if isinstance(edge_data, dict):
            if k in edge_data:
                d = edge_data[k]
            else:
                d = min(edge_data.values(), key=lambda e: float(e.get('length', 100.0)))
        else:
            d = edge_data

        geom = d.get('geometry')
        if geom is not None and hasattr(geom, 'coords'):
            return [[float(lat), float(lng)] for lng, lat in geom.coords]

        u_node = self.graph.nodes.get(u, {'lat': 23.77, 'lng': 90.39})
        v_node = self.graph.nodes.get(v, {'lat': 23.77, 'lng': 90.39})
        return [[float(u_node['lat']), float(u_node['lng'])], [float(v_node['lat']), float(v_node['lng'])]]

    def set_edge_constraint(
        self,
        u: int,
        v: int,
        action: str = "block",
        corridor_radius_meters: float = 180.0
    ) -> List[Dict[str, Any]]:
        """
        Applies a road constraint to edge (u, v) and nearby corridor edges (two-way avenues).
        Actions:
          - 'block': closed/collapsed (cost = inf)
          - 'heavy_traffic': 4.0x travel time
          - 'severe_congestion': 2.5x travel time
          - 'hazard': flood/hazard zone (cost = inf)
          - 'clear': reset to normal
        """
        # Determine target center point
        u_node = self.graph.nodes[u]
        v_node = self.graph.nodes[v]
        mid_lat = (u_node['lat'] + v_node['lat']) / 2.0
        mid_lng = (u_node['lng'] + v_node['lng']) / 2.0

        # Find all edges within corridor radius
        affected_edges = []
        for eu, ev, ek, d in self.graph.edges(keys=True, data=True):
            en_lat = self.graph.nodes[eu]['lat']
            en_lng = self.graph.nodes[eu]['lng']
            dist = haversine_distance(mid_lat, mid_lng, en_lat, en_lng)

            # Direct match or within corridor
            if (eu == u and ev == v) or (eu == v and ev == u) or (dist <= corridor_radius_meters):
                coords = self.extract_edge_coords(eu, ev, ek)
                road_name = d.get('name', 'Dhaka Corridor')

                if action in ("block", "hazard"):
                    d['blocked'] = True
                    d['hazard_zone'] = (action == "hazard")
                    d['traffic_factor'] = 5.0
                    self.active_constraints[(eu, ev)] = {
                        "u": eu,
                        "v": ev,
                        "blocked": True,
                        "hazard_zone": (action == "hazard"),
                        "traffic_factor": 5.0,
                        "name": road_name,
                        "lat": mid_lat,
                        "lng": mid_lng,
                        "geometry_coords": coords
                    }
                elif action == "heavy_traffic":
                    d['blocked'] = False
                    d['hazard_zone'] = False
                    d['traffic_factor'] = 4.0
                    self.active_constraints[(eu, ev)] = {
                        "u": eu,
                        "v": ev,
                        "blocked": False,
                        "hazard_zone": False,
                        "traffic_factor": 4.0,
                        "name": road_name,
                        "lat": mid_lat,
                        "lng": mid_lng,
                        "geometry_coords": coords
                    }
                elif action == "severe_congestion":
                    d['blocked'] = False
                    d['hazard_zone'] = False
                    d['traffic_factor'] = 2.5
                    self.active_constraints[(eu, ev)] = {
                        "u": eu,
                        "v": ev,
                        "blocked": False,
                        "hazard_zone": False,
                        "traffic_factor": 2.5,
                        "name": road_name,
                        "lat": mid_lat,
                        "lng": mid_lng,
                        "geometry_coords": coords
                    }
                elif action == "clear":
                    d['blocked'] = False
                    d['hazard_zone'] = False
                    d['traffic_factor'] = 1.0
                    self.active_constraints.pop((eu, ev), None)

                affected_edges.append((eu, ev))

        return list(self.active_constraints.values())

    def _edge_traversal_weight(self, d: Any) -> Optional[float]:
        """
        Calculates travel time for NetworkX shortest path.
        Returns None for blocked / hazard edges so NetworkX treats them as non-existent and routes around them.
        Handles both single edge dicts and MultiDiGraph parallel edge dicts {key: edge_attr}.
        """
        if not isinstance(d, dict):
            return None
        # Check if MultiDiGraph parallel edge dict: {0: {...}, 1: {...}}
        if d and any(isinstance(v, dict) for v in d.values()):
            valid_times = []
            for edge_attr in d.values():
                if isinstance(edge_attr, dict):
                    if not edge_attr.get('blocked', False) and not edge_attr.get('hazard_zone', False):
                        base_time = float(edge_attr.get('free_flow_time', 60.0))
                        traffic = float(edge_attr.get('traffic_factor', 1.0))
                        valid_times.append(base_time * traffic)
            return min(valid_times) if valid_times else None
        else:
            if d.get('blocked', False) or d.get('hazard_zone', False):
                return None
            base_time = float(d.get('free_flow_time', 60.0))
            traffic = float(d.get('traffic_factor', 1.0))
            return base_time * traffic

    def clear_all_constraints(self) -> None:
        """Resets all road constraints to normal free-flow state."""
        self.active_constraints.clear()
        for u, v, k, d in self.graph.edges(keys=True, data=True):
            d['blocked'] = False
            d['hazard_zone'] = False
            d['traffic_factor'] = 1.0

    def compute_route(self, source_node: int, target_node: int) -> Optional[Dict[str, Any]]:
        """
        Calculates shortest path using Dijkstra with dynamic travel time weights.
        Returns:
          - path_nodes: List of node IDs
          - path_coords: Full street-following coordinate array [[lat, lng], ...]
          - distance_km: Total distance in km
          - travel_time_min: Estimated response time in minutes
        """
        try:
            path = nx.shortest_path(
                self.graph,
                source=source_node,
                target=target_node,
                weight=lambda u, v, d: self._edge_traversal_weight(d)
            )
            total_time_sec = 0.0
            total_dist_m = 0.0
            full_coords: List[List[float]] = []

            for i in range(len(path) - 1):
                u, v = path[i], path[i+1]
                edge_data = self.graph.get_edge_data(u, v)
                if not edge_data:
                    return None
                
                # Pick best traversable parallel edge
                best_edge = None
                best_w = float('inf')
                if isinstance(edge_data, dict):
                    for k, attr in edge_data.items():
                        w = self._edge_traversal_weight(attr)
                        if w is not None and w < best_w:
                            best_w = w
                            best_edge = attr
                if best_edge is None or best_w == float('inf'):
                    return None

                total_time_sec += best_w
                total_dist_m += float(best_edge.get('length', 100.0))

                # Street geometry coordinates
                seg = self.extract_edge_coords(u, v)
                if full_coords and full_coords[-1] == seg[0]:
                    full_coords.extend(seg[1:])
                else:
                    full_coords.extend(seg)

            return {
                "path_nodes": path,
                "path_coords": full_coords,
                "distance_km": round(total_dist_m / 1000.0, 3),
                "travel_time_min": round(total_time_sec / 60.0, 2)
            }
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None

    def precompute_routes_matrix(
        self,
        center_node_ids: List[int],
        incident_node_ids: List[int]
    ) -> Dict[Tuple[int, int], Dict[str, Any]]:
        """
        Precomputes travel times and paths from all Resource Center nodes to all Incident nodes.
        Uses single-source Dijkstra per center with 90-min cutoff.
        """
        matrix: Dict[Tuple[int, int], Dict[str, Any]] = {}
        unique_centers = set(center_node_ids)
        target_set = set(incident_node_ids)

        for c_node in unique_centers:
            if c_node not in self.graph:
                continue
            try:
                # 5400s = 90 min cutoff
                lengths, paths = nx.single_source_dijkstra(
                    self.graph,
                    source=c_node,
                    cutoff=5400.0,
                    weight=lambda u, v, d: self._edge_traversal_weight(d)
                )
                for inc_node in target_set:
                    if inc_node in paths:
                        path = paths[inc_node]
                        time_sec = lengths[inc_node]
                        if math.isinf(time_sec):
                            continue
                        
                        dist_m = 0.0
                        for i in range(len(path) - 1):
                            u, v = path[i], path[i+1]
                            ed = self.graph.get_edge_data(u, v)
                            best_edge = None
                            best_w = float('inf')
                            if isinstance(ed, dict):
                                for k, attr in ed.items():
                                    w = self._edge_traversal_weight(attr)
                                    if w is not None and w < best_w:
                                        best_w = w
                                        best_edge = attr
                            if best_edge is not None:
                                dist_m += float(best_edge.get('length', 100.0))

                        matrix[(c_node, inc_node)] = {
                            "path_nodes": path,
                            "distance_km": round(dist_m / 1000.0, 3),
                            "travel_time_min": round(time_sec / 60.0, 2)
                        }
            except Exception as e:
                logger.error(f"Error in precomputing routes for center {c_node}: {e}")

        return matrix

    def get_path_coords(self, path_nodes: List[int]) -> List[List[float]]:
        """Constructs full street-following coordinate array for given node path."""
        if not path_nodes:
            return []
        if len(path_nodes) == 1:
            n = self.graph.nodes[path_nodes[0]]
            return [[float(n['lat']), float(n['lng'])]]

        full_coords: List[List[float]] = []
        for i in range(len(path_nodes) - 1):
            u, v = path_nodes[i], path_nodes[i+1]
            seg = self.extract_edge_coords(u, v)
            if full_coords and full_coords[-1] == seg[0]:
                full_coords.extend(seg[1:])
            else:
                full_coords.extend(seg)
        return full_coords

# Singleton instance
dhaka_network = DhakaRoadNetwork()
