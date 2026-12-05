"""
Depth-Limited Alpha-Beta Pruning Search (Matching Lecture Slide 6).

- `alpha` starts at -inf, updated ONLY at MAX nodes; prune when v >= beta.
- `beta` starts at +inf, updated ONLY at MIN nodes; prune when v <= alpha.
- Supports configurable Move Ordering and exact verification against Minimax.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from src.algorithms.common import SearchResult, order_actions
from src.algorithms.minimax import minimax_search
from src.game.state import GameAction, GameState
from src.game.utility import evaluate_state


def alphabeta_search(
    state: GameState,
    depth: int = 3,
    move_ordering: bool = True,
) -> SearchResult:
    """Runs depth-limited Alpha-Beta Pruning and returns unified SearchResult."""
    t0 = time.perf_counter()
    nodes_visited = 0
    nodes_expanded = 0
    prune_cutoffs = 0
    max_depth_reached = 0
    root_children: List[Dict[str, Any]] = []

    def max_value(
        s: GameState,
        ply: int,
        alpha: float,
        beta: float,
    ) -> Tuple[float, Optional[GameAction]]:
        nonlocal nodes_visited, nodes_expanded, prune_cutoffs, max_depth_reached
        nodes_visited += 1
        if ply > max_depth_reached:
            max_depth_reached = ply

        if s.is_terminal() or ply >= depth:
            return evaluate_state(s, use_perceived=False), None

        actions = s.legal_actions()
        if not actions:
            return evaluate_state(s, use_perceived=False), None
        nodes_expanded += 1
        if move_ordering:
            actions = order_actions(s, actions)

        best_v = float("-inf")
        best_a: Optional[GameAction] = None
        for idx, act in enumerate(actions):
            nxt = s.apply_action(act)
            if nxt.to_move == "MAX":
                v, _ = max_value(nxt, ply + 1, alpha, beta)
            else:
                v, _ = min_value(nxt, ply + 1, alpha, beta)
            if ply == 0:
                root_children.append(
                    {"action": act.label(), "value": round(v, 4), "player": "MAX"}
                )
            if v > best_v:
                best_v = v
                best_a = act
            if best_v >= beta:
                if idx < len(actions) - 1:
                    prune_cutoffs += 1
                return best_v, best_a
            alpha = max(alpha, best_v)
        return best_v, best_a

    def min_value(
        s: GameState,
        ply: int,
        alpha: float,
        beta: float,
    ) -> Tuple[float, Optional[GameAction]]:
        nonlocal nodes_visited, nodes_expanded, prune_cutoffs, max_depth_reached
        nodes_visited += 1
        if ply > max_depth_reached:
            max_depth_reached = ply

        if s.is_terminal() or ply >= depth:
            return evaluate_state(s, use_perceived=False), None

        actions = s.legal_actions()
        if not actions:
            return evaluate_state(s, use_perceived=False), None
        nodes_expanded += 1
        if move_ordering:
            actions = order_actions(s, actions)

        best_v = float("inf")
        best_a: Optional[GameAction] = None
        for idx, act in enumerate(actions):
            nxt = s.apply_action(act)
            if nxt.to_move == "MAX":
                v, _ = max_value(nxt, ply + 1, alpha, beta)
            else:
                v, _ = min_value(nxt, ply + 1, alpha, beta)
            if ply == 0:
                root_children.append(
                    {"action": act.label(), "value": round(v, 4), "player": "MIN"}
                )
            if v < best_v:
                best_v = v
                best_a = act
            if best_v <= alpha:
                if idx < len(actions) - 1:
                    prune_cutoffs += 1
                return best_v, best_a
            beta = min(beta, best_v)
        return best_v, best_a

    if state.to_move == "MAX":
        val, best_act = max_value(state, 0, float("-inf"), float("inf"))
    else:
        val, best_act = min_value(state, 0, float("-inf"), float("inf"))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    algo_name = "alphabeta_ordered" if move_ordering else "alphabeta_unordered"
    return SearchResult(
        algorithm=algo_name,
        best_action=best_act,
        value=round(val, 4),
        nodes_visited=nodes_visited,
        nodes_expanded=nodes_expanded,
        nodes_pruned=prune_cutoffs,
        exact_nodes_avoided=0,
        pruning_pct=0.0,
        max_depth_reached=max_depth_reached,
        layers_expanded=max_depth_reached,
        tree_nodes_created=nodes_visited,
        rollout_count=0,
        runtime_ms=round(elapsed_ms, 4),
        root_child_stats=root_children,
    )


def compare_minimax_and_alphabeta(
    state: GameState,
    depth: int = 3,
    move_ordering: bool = True,
) -> Dict[str, Any]:
    """
    Runs both plain Minimax and Alpha-Beta Pruning on the exact same state,
    verifies value equivalence, and computes exact nodes avoided + pruning %.
    """
    mm = minimax_search(state, depth=depth)
    ab = alphabeta_search(state, depth=depth, move_ordering=move_ordering)

    avoided = max(0, mm.nodes_visited - ab.nodes_visited)
    pct = round((avoided / mm.nodes_visited * 100.0), 2) if mm.nodes_visited > 0 else 0.0
    ab.exact_nodes_avoided = avoided
    ab.pruning_pct = pct

    values_match = abs(mm.value - ab.value) < 1e-5
    actions_match = (
        (mm.best_action is None and ab.best_action is None)
        or (mm.best_action == ab.best_action)
    )
    return {
        "minimax": mm,
        "alphabeta": ab,
        "exact_nodes_avoided": avoided,
        "pruning_pct": pct,
        "values_match": values_match,
        "actions_match": actions_match,
    }
