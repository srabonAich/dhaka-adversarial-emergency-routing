"""
Depth-Limited Minimax Search (MAX-VALUE / MIN-VALUE).

Exhaustive adversarial DFS over the sequential Coordinator (MAX) vs.
Disruption Agent (MIN) game tree up to depth limit `depth`.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from src.algorithms.common import SearchResult
from src.game.state import GameAction, GameState
from src.game.utility import evaluate_state


def minimax_search(state: GameState, depth: int = 3) -> SearchResult:
    """Runs depth-limited Minimax from `state` and returns unified SearchResult."""
    t0 = time.perf_counter()
    nodes_visited = 0
    nodes_expanded = 0
    max_depth_reached = 0
    root_children: List[Dict[str, Any]] = []

    def max_value(s: GameState, ply: int) -> Tuple[float, Optional[GameAction]]:
        nonlocal nodes_visited, nodes_expanded, max_depth_reached
        nodes_visited += 1
        if ply > max_depth_reached:
            max_depth_reached = ply

        if s.is_terminal() or ply >= depth:
            return evaluate_state(s, use_perceived=False), None

        actions = s.legal_actions()
        if not actions:
            return evaluate_state(s, use_perceived=False), None
        nodes_expanded += 1

        best_v = float("-inf")
        best_a: Optional[GameAction] = None
        for act in actions:
            nxt = s.apply_action(act)
            if nxt.to_move == "MAX":
                v, _ = max_value(nxt, ply + 1)
            else:
                v, _ = min_value(nxt, ply + 1)
            if ply == 0:
                root_children.append(
                    {"action": act.label(), "value": round(v, 4), "player": "MAX"}
                )
            if v > best_v:
                best_v = v
                best_a = act
        return best_v, best_a

    def min_value(s: GameState, ply: int) -> Tuple[float, Optional[GameAction]]:
        nonlocal nodes_visited, nodes_expanded, max_depth_reached
        nodes_visited += 1
        if ply > max_depth_reached:
            max_depth_reached = ply

        if s.is_terminal() or ply >= depth:
            return evaluate_state(s, use_perceived=False), None

        actions = s.legal_actions()
        if not actions:
            return evaluate_state(s, use_perceived=False), None
        nodes_expanded += 1

        best_v = float("inf")
        best_a: Optional[GameAction] = None
        for act in actions:
            nxt = s.apply_action(act)
            if nxt.to_move == "MAX":
                v, _ = max_value(nxt, ply + 1)
            else:
                v, _ = min_value(nxt, ply + 1)
            if ply == 0:
                root_children.append(
                    {"action": act.label(), "value": round(v, 4), "player": "MIN"}
                )
            if v < best_v:
                best_v = v
                best_a = act
        return best_v, best_a

    if state.to_move == "MAX":
        val, best_act = max_value(state, 0)
    else:
        val, best_act = min_value(state, 0)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return SearchResult(
        algorithm="minimax",
        best_action=best_act,
        value=round(val, 4),
        nodes_visited=nodes_visited,
        nodes_expanded=nodes_expanded,
        nodes_pruned=0,
        exact_nodes_avoided=0,
        pruning_pct=0.0,
        max_depth_reached=max_depth_reached,
        layers_expanded=max_depth_reached,
        tree_nodes_created=nodes_visited,
        rollout_count=0,
        runtime_ms=round(elapsed_ms, 4),
        root_child_stats=root_children,
    )
