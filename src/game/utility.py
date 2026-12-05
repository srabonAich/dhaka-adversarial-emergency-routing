"""
Configurable Normalized Objective & Heuristic Evaluation Functions.

Cost = w1 * Distance_norm + w2 * Traffic_norm + w3 * Waterlogging_norm
     + w4 * RoadDamage_norm + w5 * SafetyRisk_norm
Utility = -Cost (with goal bonus / dead-end penalty in lookahead EVAL(s)).
"""

from __future__ import annotations

import heapq
from typing import Dict, FrozenSet, Optional, Tuple

from src.game.state import EdgeMetrics, GameState, ObjectiveWeights
from src.network.dhaka_network import RoadSubgraph

GOAL_BONUS = 3500.0
DEAD_END_PENALTY = 2500.0
TARGET_SWITCH_PENALTY = 150.0

_DIST_CACHE: Dict[Tuple[int, str, int, FrozenSet[Tuple[int, int]]], Dict[int, float]] = {}
_COST_CACHE: Dict[Tuple[int, str, int, FrozenSet[Tuple[int, int]], Tuple[float, ...]], Dict[int, float]] = {}


def edge_penalty(
    length_m: float,
    m: EdgeMetrics,
    weights: Optional[ObjectiveWeights] = None,
) -> float:
    """
    Computes normalized weighted traversal cost combining all 5 road metrics.
    Higher cost = worse road; blocked roads incur prohibitive cost.
    """
    w = weights or ObjectiveWeights()
    if m.blocked:
        return 1400.0 + (length_m / 1000.0) * 200.0

    dist_norm = max(0.02, length_m / 1000.0)
    traffic_norm = min(1.0, max(0.0, m.congestion / 100.0))
    water_norm = min(1.0, max(0.0, m.waterlogging / 100.0))
    damage_norm = min(1.0, max(0.0, m.damage / 100.0))
    safety_risk_norm = min(1.0, max(0.0, (100.0 - m.safety) / 100.0))

    weighted_sum = (
        w.w_distance
        + w.w_traffic * traffic_norm
        + w.w_waterlogging * water_norm
        + w.w_damage * damage_norm
        + w.w_safety * (safety_risk_norm + 0.9 * (safety_risk_norm ** 2))
    )
    return 100.0 * dist_norm * weighted_sum


def compute_path_to_target_distances(
    network: RoadSubgraph,
    target_node: int,
    blocked_edges: Optional[FrozenSet[Tuple[int, int]]] = None,
) -> Dict[int, float]:
    """Computes shortest road distance (meters) to `target_node` avoiding `blocked_edges`."""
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
    weights: Optional[ObjectiveWeights] = None,
) -> Dict[int, float]:
    """Computes baseline multi-metric shortest-path cost to `target_node`."""
    w = weights or ObjectiveWeights()
    bset = blocked_edges or frozenset()
    cache_key = (network.size_target, network.scenario, target_node, bset, w.cache_key())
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
            nc = c + edge_penalty(e.length_m, m, w)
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
    cost_map = compute_cost_to_target(state.network, state.target_node, bset, state.weights)
    if state.current_node in cost_map:
        return cost_map[state.current_node]
    return (state.network.haversine(state.current_node, state.target_node) / 1000.0) * 420.0 + 1200.0


def _frontier_threat_penalty(state: GameState, use_perceived: bool = False) -> float:
    if state.current_node == state.target_node:
        return 0.0
    u = state.current_node
    nbrs = [v for v in state.network.out_neighbors.get(u, ()) if v not in state.visited]
    if not nbrs:
        return 450.0

    bset = _blocked_set_for_state(state, use_perceived=use_perceived)
    cost_map = compute_cost_to_target(state.network, state.target_node, bset, state.weights)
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
        score = edge_penalty(e.length_m, m, state.weights) + 3.0 * rem_v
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
