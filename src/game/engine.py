"""
Sequential Two-Player Adversarial Routing Episode Engine.

Simulates a complete emergency dispatch mission from start_node to target_node
where at each step:
  1. Coordinator Agent (MAX) selects a move using Minimax, Alpha-Beta, or MCTS.
     Note: When selecting its move in the real world, the Coordinator perceives
     only `perceived_state` (so False Information / Spoofing can genuinely lure it).
  2. Disruption Agent (MIN) selects an adversarial disruption on upcoming frontier
     edges (or NO_DISRUPTION in baseline mode).
  3. Re-routing & alternate hospital switching happen dynamically if roads block
     or degrade severely, logging every event + KPIs.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from src.game.state import (
    CoordinatorAction,
    DisruptionAction,
    EdgeMetrics,
    GameState,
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
    reached_goal: bool
    start_node: int
    initial_target: int
    final_target: int
    path: List[int]
    path_coords: List[List[float]]
    initial_planned_path: List[int]
    initial_planned_coords: List[List[float]]
    total_distance_m: float
    avg_road_safety: float
    true_cost: float
    perceived_cost: float
    true_utility: float
    perceived_utility: float
    reroute_count: int
    target_switches: int
    total_nodes_visited: int
    total_nodes_pruned: int
    exact_nodes_avoided: int
    pruning_pct: float
    max_depth_reached: int
    avg_layers_expanded: float
    total_rollouts: int
    total_runtime_ms: float
    disrupted_edges: List[Dict[str, Any]] = field(default_factory=list)
    spoofed_edges: List[Dict[str, Any]] = field(default_factory=list)
    events: List[StepEvent] = field(default_factory=list)
    first_decision_comparison: Optional[Dict[str, Any]] = None


def _compute_static_perceived_shortest_path(state: GameState) -> List[int]:
    """Computes the initial planned path using perceived edge costs (for visual baseline vs reroute)."""
    import heapq

    start = state.current_node
    goal = state.target_node
    net = state.network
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
            w = edge_penalty(net.edges[(u, v)].length_m, pm)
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


def _shortest_path_distance_avoiding(
    state: GameState,
    target: int,
    extra_blocked: Optional[Tuple[int, int]] = None,
    ignore_visited: bool = False,
) -> Optional[float]:
    """Dijkstra distance (meters) in perceived_state to check detour feasibility."""
    import heapq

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
    """BFS check in perceived_state to detect blocked/trapped corridors."""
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
    """
    Creates a search root state reflecting what the Coordinator actually perceives
    (so unrevealed FALSE_INFO edges appear safe/fast to the Coordinator).
    """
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
    algorithm: str = "alphabeta",  # "minimax", "alphabeta", "mcts"
    depth: int = 3,
    move_ordering: bool = True,
    rollouts: int = 100,
    exploration_c: float = 1.414,
    adversary_enabled: bool = True,
    adversary_policy: str = "mixed",  # "mixed" (cycles all 5 actions) or "minimax"
    max_steps: int = 300,
    seed: int = 42,
) -> EpisodeResult:
    """Runs a full multi-step adversarial emergency routing mission."""
    import random

    from src.algorithms.alphabeta import alphabeta_search
    from src.algorithms.mcts import mcts_search
    from src.algorithms.minimax import minimax_search

    rng = random.Random(seed)
    state = create_initial_state(
        network=network,
        start_node=start_node,
        target_node=target_node,
        alternate_targets=alternate_targets,
        vehicle_type=vehicle_type,
        adversary_enabled=adversary_enabled,
        max_steps=max_steps,
    )
    planned_path = _compute_static_perceived_shortest_path(state)
    current_planned_path = list(planned_path)
    planned_set = set(zip(planned_path, planned_path[1:]))

    events: List[StepEvent] = []
    disrupted_log: Dict[Tuple[int, int], Dict[str, Any]] = {}
    total_nodes_visited = 0
    total_nodes_pruned = 0
    max_depth_seen = 0
    layers_expanded_list: List[int] = []
    total_rollouts = 0
    total_runtime_ms = 0.0
    adversary_cycle = [
        "FALSE_INFO",
        "CONGESTION_SPIKE",
        "NO_DISRUPTION",
        "ROAD_BLOCK",
        "WATERLOGGING_SURGE",
        "NO_DISRUPTION",
    ]
    adv_idx = 0
    road_blocks_placed = 0
    max_road_blocks = 1

    # Pre-warm distance cache
    compute_path_to_target_distances(network, target_node)

    step_num = 0
    while not state.is_terminal() and step_num < max_steps:
        step_num += 1
        if state.to_move == "MAX":
            # If current target is blocked off without revisiting prior intersections, allow U-turn first
            # before switching hospitals, and only switch if truly unreachable even with U-turn.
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
                            details=f"Corridor blocked ahead at node {state.current_node}; ambulance turned around to re-route.",
                        )
                    )
                    continue

                switched = False
                for alt in state.alternate_targets:
                    if alt != state.target_node and _shortest_path_to_goal_exists(state, alt, ignore_visited=True):
                        state = state.apply_action(
                            CoordinatorAction(kind="SWITCH_TARGET", next_node=state.current_node, target_node=alt)
                        )
                        # Keep visited minimal after switching hospitals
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
                                details=f"Current hospital unreachable; dynamically switched to alternate facility node {alt}.",
                            )
                        )
                        switched = True
                        break
                if switched:
                    continue
                break

            # Also if immediate outgoing edges are all blocked/visited in outer loop, allow U-turn re-route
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
            else:
                raise ValueError(f"Unknown algorithm '{algorithm}'")

            total_nodes_visited += res.nodes_visited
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
            # Check if vehicle diverged from its current dynamically planned route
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
            # Track real-world node visit counts to prevent multi-turn orbital loops after U-turn reroutes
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
            if not adversary_enabled or len(legal_disruptions) == 1:
                chosen = legal_disruptions[0]
            elif adversary_policy == "minimax":
                res_min = alphabeta_search(state, depth=min(2, depth), move_ordering=True)
                chosen = res_min.best_action if isinstance(res_min.best_action, DisruptionAction) else legal_disruptions[0]
            else:
                # Cycle through all 5 disruption types for rich, realistic adversarial stress testing
                desired_kind = adversary_cycle[adv_idx % len(adversary_cycle)]
                adv_idx += 1
                matching = [a for a in legal_disruptions if isinstance(a, DisruptionAction) and a.kind == desired_kind]
                if matching:
                    # Only block road if under block cap and a reasonable local detour (< +1200m) still exists
                    if desired_kind == "ROAD_BLOCK":
                        cand = matching[0]
                        u = state.current_node
                        unvisited_out = [
                            v for v in network.out_neighbors.get(u, ())
                            if v not in state.visited and not state.get_true_metrics(u, v).blocked
                        ]
                        base_d = _shortest_path_distance_avoiding(state, state.target_node)
                        detour_d = (
                            _shortest_path_distance_avoiding(state, state.target_node, extra_blocked=cand.edge)
                            if cand.edge is not None
                            else None
                        )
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

    return EpisodeResult(
        algorithm=algorithm,
        scenario=network.scenario,
        vehicle_type=vehicle_type,
        network_size=network.num_nodes,
        adversary_enabled=adversary_enabled,
        reached_goal=(state.current_node == state.target_node),
        start_node=start_node,
        initial_target=target_node,
        final_target=state.target_node,
        path=list(state.path),
        path_coords=_coords_for_path(network, list(state.path)),
        initial_planned_path=planned_path,
        initial_planned_coords=_coords_for_path(network, planned_path),
        total_distance_m=round(state.total_distance_m, 2),
        avg_road_safety=round(avg_safety, 2),
        true_cost=round(state.true_cost_accum, 2),
        perceived_cost=round(state.perceived_cost_accum, 2),
        true_utility=evaluate_state(state, use_perceived=False),
        perceived_utility=evaluate_state(state, use_perceived=True),
        reroute_count=state.reroute_count,
        target_switches=state.target_switches,
        total_nodes_visited=total_nodes_visited,
        total_nodes_pruned=total_nodes_pruned,
        exact_nodes_avoided=0,
        pruning_pct=0.0,
        max_depth_reached=max_depth_seen,
        avg_layers_expanded=round(avg_layers, 2),
        total_rollouts=total_rollouts,
        total_runtime_ms=round(total_runtime_ms, 2),
        disrupted_edges=list(disrupted_log.values()),
        spoofed_edges=spoof_list,
        events=events,
    )
