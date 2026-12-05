"""Shared search result structures and move-ordering heuristics."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from src.game.state import CoordinatorAction, DisruptionAction, GameAction, GameState
from src.game.utility import compute_cost_to_target, edge_penalty


@dataclass
class SearchResult:
    algorithm: str
    best_action: Optional[GameAction]
    value: float
    nodes_visited: int
    nodes_expanded: int = 0
    nodes_pruned: int = 0
    exact_nodes_avoided: int = 0
    pruning_pct: float = 0.0
    max_depth_reached: int = 0
    layers_expanded: int = 0
    tree_nodes_created: int = 0
    rollout_count: int = 0
    runtime_ms: float = 0.0
    root_child_stats: List[Dict[str, Any]] = field(default_factory=list)


_DISRUPTION_PRIORITY = {
    "ROAD_BLOCK": 0,
    "FALSE_INFO": 1,
    "CONGESTION_SPIKE": 2,
    "WATERLOGGING_SURGE": 3,
    "NO_DISRUPTION": 4,
}


def order_actions(state: GameState, actions: List[GameAction]) -> List[GameAction]:
    """
    Heuristic move ordering to maximize Alpha-Beta pruning efficiency:
      - MAX: closer remaining road distance + lower edge penalty (safer, clearer).
      - MIN: highest-impact disruptions first (ROAD_BLOCK, FALSE_INFO, spikes).
    """
    if len(actions) <= 1:
        return actions

    if state.to_move == "MAX":
        bset = frozenset(edge for edge, m in state.true_deltas.items() if m.blocked)
        cost_map = compute_cost_to_target(state.network, state.target_node, bset, state.weights)
        u = state.current_node

        def max_score(act: GameAction) -> float:
            assert isinstance(act, CoordinatorAction)
            if act.kind == "SWITCH_TARGET":
                return 9000.0
            v = act.next_node
            e = state.network.edges[(u, v)]
            m = state.get_true_metrics(u, v)
            rem_v = cost_map.get(v, (state.network.haversine(v, state.target_node) / 1000.0) * 420.0 + 1200.0)
            return edge_penalty(e.length_m, m, state.weights) + 3.0 * rem_v

        return sorted(actions, key=max_score)

    def min_score(act: GameAction) -> tuple:
        assert isinstance(act, DisruptionAction)
        return (_DISRUPTION_PRIORITY.get(act.kind, 9), act.edge or (0, 0))

    return sorted(actions, key=min_score)
