"""
Utility & Heuristic Evaluation Functions for Adversarial Emergency Routing.

Incorporates all 5 required road metrics:
  1. Road Distance (edge length + shortest remaining road cost to destination)
  2. Traffic Congestion (0-100)
  3. Waterlogging Level (0-100)
  4. Road Damage (0-100) & Road Block flag
  5. Road Safety (0-100, higher = safer; unsafe roads heavily penalized)
"""

from __future__ import annotations

import heapq
from typing import Dict, FrozenSet, Optional, Tuple

from src.game.state import EdgeMetrics, GameState
from src.network.dhaka_network import RoadSubgraph

GOAL_BONUS = 3500.0
DEAD_END_PENALTY = 2500.0
TARGET_SWITCH_PENALTY = 150.0

_DIST_CACHE: Dict[Tuple[int, str, int, FrozenSet[Tuple[int, int]]], Dict[int, float]] = {}
_COST_CACHE: Dict[Tuple[int, str, int, FrozenSet[Tuple[int, int]]], Dict[int, float]] = {}


def edge_penalty(length_m: float, m: EdgeMetrics) -> float:
    """
    Computes traversal cost/penalty for a single edge combining all 5 metrics.
    Higher cost = worse road. Road safety is strongly weighted so unsafe roads
    are penalized even when congestion is low.
    """
    if m.blocked:
        return 1400.0 + (length_m / 1000.0) * 200.0

    km = max(0.02, length_m / 1000.0)
    dist_cost = km * 100.0
    cong_cost = km * (m.congestion / 100.0) * 145.0
    water_cost = km * (m.waterlogging / 100.0) * 135.0
    damage_cost = km * (m.damage / 100.0) * 115.0

    safety_deficit = max(0.0, 100.0 - m.safety) / 100.0
    # Non-linear safety penalty ensures low-safety alleys are strongly avoided
    safety_cost = km * (safety_deficit * 170.0 + (safety_deficit ** 2) * 160.0)

    return dist_cost + cong_cost + water_cost + damage_cost + safety_cost


def compute_path_to_target_distances(
    network: RoadSubgraph,
    target_node: int,
    blocked_edges: Optional[FrozenSet[Tuple[int, int]]] = None,
) -> Dict[int, float]:
    """
    Computes road-topology shortest distance (in meters) from every reachable node
    in `network` to `target_node` avoiding `blocked_edges` via reverse Dijkstra.
    """
    bset = blocked_edges or frozenset()
    cache_key = (network.size_target, network.scenario, target_node, bset)
    if cache_key in _DIST_CACHE:
        return _DIST_CACHE[cache_key]

    dist: Dict[int, float] = {target_node: 0.0}
    pq: list[Tuple[float, int]] = [(0.0, target_node)]
    while pq:
        d, v = heapq.heappop(pq)
        if d > dist.get(v, float("inf")):
            continue
        for u in network.in_neighbors.get(v, ()):
            if (u, v) in bset:
                continue
            e = network.edges[(u, v)]
            if e.blocked:
                continue
            nd = d + e.length_m
            if nd < dist.get(u, float("inf")):
                dist[u] = nd
                heapq.heappush(pq, (nd, u))

    if len(_DIST_CACHE) > 256:
        _DIST_CACHE.clear()
    _DIST_CACHE[cache_key] = dist
    return dist


def compute_cost_to_target(
    network: RoadSubgraph,
    target_node: int,
    blocked_edges: Optional[FrozenSet[Tuple[int, int]]] = None,
) -> Dict[int, float]:
    """
    Computes baseline multi-metric shortest-path cost (distance + congestion +
    waterlogging + damage + safety) to `target_node` avoiding `blocked_edges`.
    """
    bset = blocked_edges or frozenset()
    cache_key = (network.size_target, network.scenario, target_node, bset)
    if cache_key in _COST_CACHE:
        return _COST_CACHE[cache_key]

    cost_map: Dict[int, float] = {target_node: 0.0}
    pq: list[Tuple[float, int]] = [(0.0, target_node)]
    while pq:
        c, v = heapq.heappop(pq)
        if c > cost_map.get(v, float("inf")):
            continue
        for u in network.in_neighbors.get(v, ()):
            if (u, v) in bset:
                continue
            e = network.edges[(u, v)]
            if e.blocked:
                continue
            m = EdgeMetrics(
                congestion=e.congestion,
                waterlogging=e.waterlogging,
                damage=e.damage,
                safety=e.safety,
                blocked=e.blocked,
            )
            nc = c + edge_penalty(e.length_m, m)
            if nc < cost_map.get(u, float("inf")):
                cost_map[u] = nc
                heapq.heappush(pq, (nc, u))

    if len(_COST_CACHE) > 256:
        _COST_CACHE.clear()
    _COST_CACHE[cache_key] = cost_map
    return cost_map


def _blocked_set_for_state(state: GameState, use_perceived: bool = False) -> FrozenSet[Tuple[int, int]]:
    deltas = state.perceived_deltas if use_perceived else state.true_deltas
    if not deltas:
        return frozenset()
    return frozenset(edge for edge, m in deltas.items() if m.blocked)


def remaining_road_cost(state: GameState, use_perceived: bool = False) -> float:
    bset = _blocked_set_for_state(state, use_perceived=use_perceived)
    cost_map = compute_cost_to_target(state.network, state.target_node, bset)
    if state.current_node in cost_map:
        return cost_map[state.current_node]
    return (state.network.haversine(state.current_node, state.target_node) / 1000.0) * 420.0 + 1200.0


def _frontier_threat_penalty(state: GameState, use_perceived: bool = False) -> float:
    """
    Estimates immediate next-hop road quality at `state.current_node` so that
    disruptions applied by MIN on frontier edges immediately affect EVAL(s).
    """
    if state.current_node == state.target_node:
        return 0.0
    u = state.current_node
    nbrs = [v for v in state.network.out_neighbors.get(u, ()) if v not in state.visited]
    if not nbrs:
        return 450.0

    bset = _blocked_set_for_state(state, use_perceived=use_perceived)
    cost_map = compute_cost_to_target(state.network, state.target_node, bset)
    best_step_score = float("inf")
    blocked_count = 0

    for v in nbrs:
        e = state.network.edges[(u, v)]
        m = state.get_perceived_metrics(u, v) if use_perceived else state.get_true_metrics(u, v)
        if m.blocked:
            blocked_count += 1
            continue
        rem_v = cost_map.get(
            v,
            (state.network.haversine(v, state.target_node) / 1000.0) * 420.0 + 1200.0,
        )
        score = edge_penalty(e.length_m, m) + 3.0 * rem_v
        if not use_perceived and (u, v) in state.spoofed_edges and not state.spoofed_edges[(u, v)].revealed:
            score += 55.0
        if score < best_step_score:
            best_step_score = score

    if best_step_score == float("inf"):
        return 800.0

    base_rem = 3.0 * remaining_road_cost(state, use_perceived=use_perceived)
    return max(0.0, (best_step_score - base_rem) * 0.5) + blocked_count * 35.0


def evaluate_state(state: GameState, use_perceived: bool = False) -> float:
    """
    Scalar utility EVAL(s) / UTILITY(s, MAX).
    MAX (Coordinator) maximizes this value; MIN (Disruption Agent) minimizes it.

    Higher utility = reached goal, shorter/safer remaining route, lower accumulated
    congestion/waterlogging/damage, higher road safety, no dead-ends.
    """
    if state.current_node == state.target_node:
        accum = state.perceived_cost_accum if use_perceived else state.true_cost_accum
        return round(
            GOAL_BONUS - accum - state.target_switches * TARGET_SWITCH_PENALTY,
            4,
        )

    moves = state.coordinator_actions()
    if len(moves) == 0:
        accum = state.perceived_cost_accum if use_perceived else state.true_cost_accum
        return round(-DEAD_END_PENALTY - accum - state.revisit_penalty_accum, 4)

    accum = state.perceived_cost_accum if use_perceived else state.true_cost_accum
    rem_cost = 3.0 * remaining_road_cost(state, use_perceived=use_perceived)
    threat = _frontier_threat_penalty(state, use_perceived=use_perceived)
    switch_pen = state.target_switches * TARGET_SWITCH_PENALTY
    revisit_pen = state.revisit_penalty_accum

    return round(1500.0 - accum - rem_cost - threat - switch_pen - revisit_pen, 4)


def normalized_utility(state: GameState) -> float:
    """Maps EVAL(s) smoothly into [0.0, 1.0] for two-player MCTS UCB1."""
    raw = evaluate_state(state, use_perceived=False)
    scaled = (raw + 2800.0) / 6500.0
    return max(0.0, min(1.0, scaled))
