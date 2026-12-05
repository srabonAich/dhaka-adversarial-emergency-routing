"""
Sequential Two-Player Adversarial Routing Episode Engine.

Simulates a complete emergency dispatch mission from start_node to target_node
where at each step:
  1. Coordinator Agent (MAX) selects a move using Minimax, Alpha-Beta, or MCTS.
     The Coordinator observes `perceived_state`, while route evaluation uses `true_state`.
  2. Disruption Agent (MIN) applies disruptions according to `DisruptionConfig`
     (Traffic Congestion, Waterlogging, Road Block, False Information, No Disruption,
     Random, or Mixed).
  3. Re-routing, alternate hospital switching, and alternative route extraction
     are tracked and logged turn-by-turn.
"""

from __future__ import annotations

import heapq
import random
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from src.game.state import (
    CoordinatorAction,
    DisruptionAction,
    DisruptionConfig,
    GameState,
    ObjectiveWeights,
    create_initial_state,
)
from src.game.utility import compute_path_to_target_distances, edge_penalty, evaluate_state
from src.network.dhaka_network import RoadSubgraph


@dataclass
class StepEvent:
    step: int
    player: str  # "MAX" or "MIN"
    action_type: str
    action_label: str
    from_node: Optional[int] = None
    to_node: Optional[int] = None
    edge: Optional[Tuple[int, int]] = None
    road_name: Optional[str] = None
    perceived_utility: float = 0.0
    true_utility: float = 0.0
    nodes_visited: int = 0
    nodes_expanded: int = 0
    nodes_pruned: int = 0
    max_depth_reached: int = 0
    layers_expanded: int = 0
    rollout_count: int = 0
    runtime_ms: float = 0.0
    details: str = ""
    spoof_info: Optional[Dict[str, Any]] = None


@dataclass
class EpisodeResult:
    algorithm: str
    scenario: str
    vehicle_type: str
    network_size: int
    adversary_enabled: bool
    disruption_mode: str
    reached_goal: bool
    start_node: int
    initial_target: int
    final_target: int
    path: List[int]
    path_coords: List[List[float]]
    initial_planned_path: List[int]
    initial_planned_coords: List[List[float]]
    alternative_routes: List[Dict[str, Any]]
    total_distance_m: float
    avg_road_safety: float
    true_cost: float
    perceived_cost: float
    final_utility: float  # Utility = -ActualCost
    true_utility: float   # Search EVAL(s) utility
    perceived_utility: float
    reroute_count: int
    target_switches: int
    total_nodes_visited: int
    total_nodes_expanded: int
    total_nodes_pruned: int
    exact_nodes_avoided: int
    pruning_pct: float
    max_depth_reached: int
    avg_layers_expanded: float
    total_rollouts: int
    avg_mcts_reward: float
    total_runtime_ms: float
    disrupted_edges: List[Dict[str, Any]] = field(default_factory=list)
    spoofed_edges: List[Dict[str, Any]] = field(default_factory=list)
    events: List[StepEvent] = field(default_factory=list)
    first_decision_comparison: Optional[Dict[str, Any]] = None


def _compute_static_perceived_shortest_path(
    state: GameState,
    penalized_edges: Optional[Set[Tuple[int, int]]] = None,
) -> List[int]:
    """Computes shortest perceived path from current_node to target_node."""
    start = state.current_node
    goal = state.target_node
    net = state.network
    pen = penalized_edges or set()
    dist: Dict[int, float] = {start: 0.0}
    parent: Dict[int, int] = {}
    pq: List[Tuple[float, int]] = [(0.0, start)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == goal:
            break
        if d > dist.get(u, float("inf")):
            continue
        for v in net.out_neighbors.get(u, ()):
            pm = state.get_perceived_metrics(u, v)
            if pm.blocked:
                continue
            w = edge_penalty(net.edges[(u, v)].length_m, pm, state.weights)
            if (u, v) in pen:
                w *= 2.8
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                parent[v] = u
                heapq.heappush(pq, (nd, v))
    if goal not in parent and start != goal:
        return [start]
    path = [goal]
    cur = goal
    while cur != start:
        cur = parent[cur]
        path.append(cur)
    path.reverse()
    return path


def _compute_alternative_routes(
    network: RoadSubgraph,
    initial_state: GameState,
    primary_path: List[int],
    final_path: List[int],
) -> List[Dict[str, Any]]:
    """Extracts up to 2 distinct alternative Dhaka road routes for visualization."""
    alts: List[Dict[str, Any]] = []
    seen_paths = {tuple(primary_path), tuple(final_path)}
    pen_edges: Set[Tuple[int, int]] = set(zip(primary_path, primary_path[1:]))
    for idx in range(2):
        alt_nodes = _compute_static_perceived_shortest_path(initial_state, penalized_edges=pen_edges)
        if len(alt_nodes) >= 2 and tuple(alt_nodes) not in seen_paths:
            seen_paths.add(tuple(alt_nodes))
            dist_m = sum(
                network.edges[(u, v)].length_m
                for u, v in zip(alt_nodes, alt_nodes[1:])
                if (u, v) in network.edges
            )
            alts.append(
                {
                    "label": f"Alternative Route {idx + 1}",
                    "path": alt_nodes,
                    "coords": _coords_for_path(network, alt_nodes),
                    "distance_m": round(dist_m, 2),
                }
            )
            pen_edges.update(zip(alt_nodes, alt_nodes[1:]))
    return alts


def _shortest_path_distance_avoiding(
    state: GameState,
    target: int,
    extra_blocked: Optional[Tuple[int, int]] = None,
    ignore_visited: bool = False,
) -> Optional[float]:
    if state.current_node == target:
        return 0.0
    blocked_base = state.visited if not ignore_visited else set()
    dist: Dict[int, float] = {state.current_node: 0.0}
    pq: List[Tuple[float, int]] = [(0.0, state.current_node)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == target:
            return d
        if d > dist.get(u, float("inf")):
            continue
        for v in state.network.out_neighbors.get(u, ()):
            if not ignore_visited and v in blocked_base:
                continue
            if extra_blocked is not None and (u, v) == extra_blocked:
                continue
            if state.get_perceived_metrics(u, v).blocked:
                continue
            nd = d + state.network.edges[(u, v)].length_m
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return None


def _shortest_path_to_goal_exists(
    state: GameState,
    target: int,
    extra_blocked: Optional[Tuple[int, int]] = None,
    ignore_visited: bool = False,
) -> bool:
    if state.current_node == target:
        return True
    q = deque([state.current_node])
    seen = {state.current_node} if ignore_visited else set(state.visited)
    while q:
        u = q.popleft()
        for v in state.network.out_neighbors.get(u, ()):
            if v in seen:
                continue
            if extra_blocked is not None and (u, v) == extra_blocked:
                continue
            if state.get_perceived_metrics(u, v).blocked:
                continue
            if v == target:
                return True
            seen.add(v)
            q.append(v)
    return False


def _to_perceived_search_state(state: GameState) -> GameState:
    return state.clone_with(
        true_deltas=dict(state.perceived_deltas),
        spoofed_edges={
            k: rec for k, rec in state.spoofed_edges.items() if rec.revealed
        },
        revisit_penalty_accum=0.0,
    )


def _coords_for_path(network: RoadSubgraph, path: List[int]) -> List[List[float]]:
    if not path:
        return []
    if len(path) == 1:
        n = network.nodes[path[0]]
        return [[n.lat, n.lng]]
    coords: List[List[float]] = []
    for i in range(len(path) - 1):
        u, v = path[i], path[i + 1]
        if (u, v) in network.edges:
            seg = [[pt[0], pt[1]] for pt in network.edges[(u, v)].coords]
        else:
            nu, nv = network.nodes[u], network.nodes[v]
            seg = [[nu.lat, nu.lng], [nv.lat, nv.lng]]
        if coords and coords[-1] == seg[0]:
            coords.extend(seg[1:])
        else:
            coords.extend(seg)
    return coords


def run_adversarial_episode(
    network: RoadSubgraph,
    start_node: int,
    target_node: int,
    *,
    alternate_targets: Optional[List[int]] = None,
    vehicle_type: str = "Ambulance",
    algorithm: str = "alphabeta",
    depth: int = 3,
    move_ordering: bool = True,
    rollouts: int = 100,
    exploration_c: float = 1.414,
    adversary_enabled: bool = True,
    adversary_policy: str = "mixed",
    disruption_config: Optional[DisruptionConfig] = None,
    weights: Optional[ObjectiveWeights] = None,
    max_steps: int = 300,
    seed: int = 42,
) -> EpisodeResult:
    """Runs a full multi-step adversarial emergency routing mission."""
    from src.algorithms.alphabeta import alphabeta_search
    from src.algorithms.mcts import mcts_search
    from src.algorithms.minimax import minimax_search

    d_cfg = disruption_config or DisruptionConfig(
        mode="NO_DISRUPTION" if not adversary_enabled else "MIXED",
        seed=seed,
    )
    eff_adversary = adversary_enabled and (d_cfg.mode != "NO_DISRUPTION")
    rng = random.Random(d_cfg.seed if disruption_config is not None else seed)

    state = create_initial_state(
        network=network,
        start_node=start_node,
        target_node=target_node,
        alternate_targets=alternate_targets,
        vehicle_type=vehicle_type,
        adversary_enabled=eff_adversary,
        max_steps=max_steps,
        weights=weights,
        disruption_config=d_cfg,
    )
    planned_path = _compute_static_perceived_shortest_path(state)
    current_planned_path = list(planned_path)

    events: List[StepEvent] = []
    disrupted_log: Dict[Tuple[int, int], Dict[str, Any]] = {}
    total_nodes_visited = 0
    total_nodes_expanded = 0
    total_nodes_pruned = 0
    max_depth_seen = 0
    layers_expanded_list: List[int] = []
    mcts_rewards: List[float] = []
    total_rollouts = 0
    total_runtime_ms = 0.0

    adversary_cycle: List[str] = ["CONGESTION_SPIKE", "WATERLOGGING_SURGE", "NO_DISRUPTION"]
    if d_cfg.allow_false_info:
        adversary_cycle.insert(0, "FALSE_INFO")
    if d_cfg.allow_road_block:
        adversary_cycle.insert(3 if d_cfg.allow_false_info else 2, "ROAD_BLOCK")

    adv_idx = 0
    road_blocks_placed = 0
    max_road_blocks = 2 if d_cfg.mode == "ROAD_BLOCK" else 1

    compute_path_to_target_distances(network, target_node)

    step_num = 0
    while not state.is_terminal() and step_num < max_steps:
        step_num += 1
        if state.to_move == "MAX":
            if not _shortest_path_to_goal_exists(state, state.target_node, ignore_visited=False):
                if _shortest_path_to_goal_exists(state, state.target_node, ignore_visited=True) and len(state.visited) > 1:
                    state = state.clone_with(
                        visited=frozenset({state.current_node}),
                        reroute_count=state.reroute_count + 1,
                    )
                    current_planned_path = _compute_static_perceived_shortest_path(state)
                    events.append(
                        StepEvent(
                            step=step_num,
                            player="MAX",
                            action_type="REROUTE_UTURN",
                            action_label=f"RerouteTurnaround({state.current_node})",
                            from_node=state.current_node,
                            to_node=state.current_node,
                            perceived_utility=evaluate_state(state, use_perceived=True),
                            true_utility=evaluate_state(state, use_perceived=False),
                            details=f"Corridor blocked ahead at node {state.current_node}; vehicle turned around to re-route.",
                        )
                    )
                    continue

                switched = False
                for alt in state.alternate_targets:
                    if alt != state.target_node and _shortest_path_to_goal_exists(state, alt, ignore_visited=True):
                        state = state.apply_action(
                            CoordinatorAction(kind="SWITCH_TARGET", next_node=state.current_node, target_node=alt)
                        )
                        state = state.clone_with(visited=frozenset({state.current_node}), to_move="MAX")
                        current_planned_path = _compute_static_perceived_shortest_path(state)
                        events.append(
                            StepEvent(
                                step=step_num,
                                player="MAX",
                                action_type="SWITCH_TARGET",
                                action_label=f"SwitchTarget({alt})",
                                from_node=state.current_node,
                                to_node=state.current_node,
                                perceived_utility=evaluate_state(state, use_perceived=True),
                                true_utility=evaluate_state(state, use_perceived=False),
                                details=f"Current hospital unreachable; switched to alternate facility node {alt}.",
                            )
                        )
                        switched = True
                        break
                if switched:
                    continue
                break

            if len(state.coordinator_actions()) == 0 and len(state.visited) > 1:
                state = state.clone_with(
                    visited=frozenset({state.current_node}),
                    reroute_count=state.reroute_count + 1,
                )
                current_planned_path = _compute_static_perceived_shortest_path(state)
                if state.is_terminal():
                    break

            search_state = _to_perceived_search_state(state)
            if algorithm == "minimax":
                res = minimax_search(search_state, depth=depth)
            elif algorithm == "alphabeta":
                res = alphabeta_search(search_state, depth=depth, move_ordering=move_ordering)
            elif algorithm == "mcts":
                res = mcts_search(
                    search_state,
                    rollouts=rollouts,
                    exploration_c=exploration_c,
                    rng=rng,
                )
                mcts_rewards.append(res.value)
            else:
                raise ValueError(f"Unknown algorithm '{algorithm}'")

            total_nodes_visited += res.nodes_visited
            total_nodes_expanded += res.nodes_expanded
            total_nodes_pruned += res.nodes_pruned
            max_depth_seen = max(max_depth_seen, res.max_depth_reached)
            if res.layers_expanded > 0:
                layers_expanded_list.append(res.layers_expanded)
            total_rollouts += res.rollout_count
            total_runtime_ms += res.runtime_ms

            action = res.best_action
            if action is None:
                break

            u = state.current_node
            expected_next = None
            if len(current_planned_path) >= 2 and current_planned_path[0] == u:
                expected_next = current_planned_path[1]

            was_rerouted = (
                isinstance(action, CoordinatorAction)
                and action.kind == "MOVE"
                and expected_next is not None
                and action.next_node != expected_next
            )
            state = state.apply_action(action)
            if action.kind == "MOVE":
                vc = dict(state.node_visit_counts)
                vc[state.current_node] = vc.get(state.current_node, 0) + 1
                state = state.clone_with(node_visit_counts=vc, revisit_penalty_accum=0.0)
            if was_rerouted:
                state = state.clone_with(reroute_count=state.reroute_count + 1)
                current_planned_path = _compute_static_perceived_shortest_path(state)
            elif len(current_planned_path) >= 2 and current_planned_path[0] == u:
                current_planned_path = current_planned_path[1:]

            edge_used = (u, action.next_node) if action.kind == "MOVE" else None
            road_name = network.edges[edge_used].name if edge_used and edge_used in network.edges else None
            spoof_hit = None
            if edge_used and edge_used in state.spoofed_edges:
                rec = state.spoofed_edges[edge_used]
                spoof_hit = {
                    "edge": list(edge_used),
                    "reported_congestion": rec.perceived.congestion,
                    "actual_congestion": rec.true.congestion,
                    "reported_safety": rec.perceived.safety,
                    "actual_safety": rec.true.safety,
                }
            events.append(
                StepEvent(
                    step=step_num,
                    player="MAX",
                    action_type=action.kind,
                    action_label=action.label(),
                    from_node=u,
                    to_node=state.current_node,
                    edge=edge_used,
                    road_name=road_name,
                    perceived_utility=evaluate_state(state, use_perceived=True),
                    true_utility=evaluate_state(state, use_perceived=False),
                    nodes_visited=res.nodes_visited,
                    nodes_expanded=res.nodes_expanded,
                    nodes_pruned=res.nodes_pruned,
                    max_depth_reached=res.max_depth_reached,
                    layers_expanded=res.layers_expanded,
                    rollout_count=res.rollout_count,
                    runtime_ms=round(res.runtime_ms, 3),
                    details=(
                        f"Moved along {road_name or 'street'} ({u}->{state.current_node})"
                        + (" [SPOOFED EDGE REVEALED!]" if spoof_hit else "")
                        + (" [RE-ROUTED]" if was_rerouted else "")
                    ),
                    spoof_info=spoof_hit,
                )
            )
        else:
            # MIN (Disruption Agent) turn
            legal_disruptions = state.disruption_actions()
            chosen: Optional[DisruptionAction] = None
            if not eff_adversary or d_cfg.mode == "NO_DISRUPTION" or len(legal_disruptions) == 1:
                chosen = DisruptionAction(kind="NO_DISRUPTION")
            elif d_cfg.mode == "RANDOM":
                # Pick randomly from legal disruption actions, checking road-block safety
                pool = list(legal_disruptions)
                rng.shuffle(pool)
                for cand in pool:
                    if cand.kind == "ROAD_BLOCK":
                        u = state.current_node
                        unvisited_out = [
                            v for v in network.out_neighbors.get(u, ())
                            if v not in state.visited and not state.get_true_metrics(u, v).blocked
                        ]
                        base_d = _shortest_path_distance_avoiding(state, state.target_node)
                        detour_d = _shortest_path_distance_avoiding(state, state.target_node, extra_blocked=cand.edge) if cand.edge else None
                        if not (road_blocks_placed < max_road_blocks and len(unvisited_out) >= 2 and base_d and detour_d and (detour_d - base_d) <= 450.0):
                            continue
                        road_blocks_placed += 1
                    chosen = cand
                    break
            elif d_cfg.mode in ("CONGESTION_SPIKE", "WATERLOGGING_SURGE", "FALSE_INFO", "ROAD_BLOCK"):
                matching = [a for a in legal_disruptions if isinstance(a, DisruptionAction) and a.kind == d_cfg.mode]
                if d_cfg.mode == "ROAD_BLOCK" and matching:
                    cand = matching[0]
                    u = state.current_node
                    unvisited_out = [
                        v for v in network.out_neighbors.get(u, ())
                        if v not in state.visited and not state.get_true_metrics(u, v).blocked
                    ]
                    base_d = _shortest_path_distance_avoiding(state, state.target_node)
                    detour_d = _shortest_path_distance_avoiding(state, state.target_node, extra_blocked=cand.edge) if cand.edge else None
                    if road_blocks_placed < max_road_blocks and len(unvisited_out) >= 2 and base_d and detour_d and (detour_d - base_d) <= 450.0:
                        road_blocks_placed += 1
                        chosen = cand
                    else:
                        chosen = DisruptionAction(kind="NO_DISRUPTION")
                else:
                    chosen = matching[0] if matching else DisruptionAction(kind="NO_DISRUPTION")
            elif adversary_policy == "minimax":
                res_min = alphabeta_search(state, depth=min(2, depth), move_ordering=True)
                chosen = res_min.best_action if isinstance(res_min.best_action, DisruptionAction) else legal_disruptions[0]
            else:
                desired_kind = adversary_cycle[adv_idx % len(adversary_cycle)]
                adv_idx += 1
                matching = [a for a in legal_disruptions if isinstance(a, DisruptionAction) and a.kind == desired_kind]
                if matching:
                    if desired_kind == "ROAD_BLOCK":
                        cand = matching[0]
                        u = state.current_node
                        unvisited_out = [
                            v for v in network.out_neighbors.get(u, ())
                            if v not in state.visited and not state.get_true_metrics(u, v).blocked
                        ]
                        base_d = _shortest_path_distance_avoiding(state, state.target_node)
                        detour_d = _shortest_path_distance_avoiding(state, state.target_node, extra_blocked=cand.edge) if cand.edge else None
                        keeps_reachable = (
                            road_blocks_placed < max_road_blocks
                            and len(unvisited_out) >= 2
                            and base_d is not None
                            and detour_d is not None
                            and (detour_d - base_d) <= 450.0
                        )
                        if keeps_reachable:
                            road_blocks_placed += 1
                        else:
                            matching = [a for a in legal_disruptions if isinstance(a, DisruptionAction) and a.kind == "CONGESTION_SPIKE"]
                    chosen = matching[0] if matching else legal_disruptions[0]
                else:
                    chosen = legal_disruptions[0]

            if chosen is None:
                chosen = DisruptionAction(kind="NO_DISRUPTION")

            state = state.apply_action(chosen)
            edge = chosen.edge
            road_name = network.edges[edge].name if edge and edge in network.edges else None
            if edge is not None and chosen.kind != "NO_DISRUPTION":
                tm = state.get_true_metrics(*edge)
                pm = state.get_perceived_metrics(*edge)
                e_obj = network.edges[edge]
                disrupted_log[edge] = {
                    "u": edge[0],
                    "v": edge[1],
                    "road_name": e_obj.name,
                    "coords": [list(pt) for pt in e_obj.coords],
                    "action": chosen.kind,
                    "true_congestion": tm.congestion,
                    "perceived_congestion": pm.congestion,
                    "true_waterlogging": tm.waterlogging,
                    "true_damage": tm.damage,
                    "true_safety": tm.safety,
                    "perceived_safety": pm.safety,
                    "blocked": tm.blocked,
                    "spoofed": chosen.kind == "FALSE_INFO",
                }

            events.append(
                StepEvent(
                    step=step_num,
                    player="MIN",
                    action_type=chosen.kind,
                    action_label=chosen.label(),
                    edge=edge,
                    road_name=road_name,
                    perceived_utility=evaluate_state(state, use_perceived=True),
                    true_utility=evaluate_state(state, use_perceived=False),
                    details=(
                        f"Adversary applied {chosen.kind} on {road_name}"
                        if edge and chosen.kind != "NO_DISRUPTION"
                        else "Adversary took NO_DISRUPTION (baseline step)"
                    ),
                )
            )

    avg_safety = (state.safety_sum / state.edges_traversed) if state.edges_traversed > 0 else 100.0
    spoof_list = [
        {
            "u": rec.edge[0],
            "v": rec.edge[1],
            "road_name": network.edges[rec.edge].name,
            "coords": [list(pt) for pt in network.edges[rec.edge].coords],
            "reported_congestion": rec.perceived.congestion,
            "actual_congestion": rec.true.congestion,
            "reported_waterlogging": rec.perceived.waterlogging,
            "actual_waterlogging": rec.true.waterlogging,
            "reported_safety": rec.perceived.safety,
            "actual_safety": rec.true.safety,
            "revealed": rec.revealed,
        }
        for rec in state.spoofed_edges.values()
    ]

    avg_layers = (
        sum(layers_expanded_list) / len(layers_expanded_list)
        if layers_expanded_list
        else float(max_depth_seen)
    )
    avg_mcts_rew = (sum(mcts_rewards) / len(mcts_rewards)) if mcts_rewards else 0.0

    init_state_for_alts = create_initial_state(
        network, start_node, target_node, weights=weights, adversary_enabled=False
    )
    alt_routes = _compute_alternative_routes(network, init_state_for_alts, planned_path, list(state.path))

    return EpisodeResult(
        algorithm=algorithm,
        scenario=network.scenario,
        vehicle_type=vehicle_type,
        network_size=network.num_nodes,
        adversary_enabled=eff_adversary,
        disruption_mode=d_cfg.mode,
        reached_goal=(state.current_node == state.target_node),
        start_node=start_node,
        initial_target=target_node,
        final_target=state.target_node,
        path=list(state.path),
        path_coords=_coords_for_path(network, list(state.path)),
        initial_planned_path=planned_path,
        initial_planned_coords=_coords_for_path(network, planned_path),
        alternative_routes=alt_routes,
        total_distance_m=round(state.total_distance_m, 2),
        avg_road_safety=round(avg_safety, 2),
        true_cost=round(state.true_cost_accum, 2),
        perceived_cost=round(state.perceived_cost_accum, 2),
        final_utility=round(-state.true_cost_accum, 2),
        true_utility=evaluate_state(state, use_perceived=False),
        perceived_utility=evaluate_state(state, use_perceived=True),
        reroute_count=state.reroute_count,
        target_switches=state.target_switches,
        total_nodes_visited=total_nodes_visited,
        total_nodes_expanded=total_nodes_expanded,
        total_nodes_pruned=total_nodes_pruned,
        exact_nodes_avoided=0,
        pruning_pct=0.0,
        max_depth_reached=max_depth_seen,
        avg_layers_expanded=round(avg_layers, 2),
        total_rollouts=total_rollouts,
        avg_mcts_reward=round(avg_mcts_rew, 4),
        total_runtime_ms=round(total_runtime_ms, 2),
        disrupted_edges=list(disrupted_log.values()),
        spoofed_edges=spoof_list,
        events=events,
    )
