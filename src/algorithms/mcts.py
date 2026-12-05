"""
Monte Carlo Tree Search (MCTS) — Two-Player Adversarial Game.

Implements all 4 standard steps faithfully:
  1. Selection: UCB1 = U(n)/N(n) + C * sqrt(ln(N(parent))/N(n)), with adversarial
     perspective (MAX maximizes avg_reward; MIN uses 1 - avg_reward).
     Unvisited nodes have UCB1 = +inf.
  2. Expansion: Expands an unexplored legal action at a leaf node.
  3. Simulation (Rollout Policy): Two-player rollout (Coordinator + Disruption Agent)
     supporting both epsilon-greedy heuristic and uniform random policies.
  4. Backpropagation: Updates visit count N and cumulative MAX reward U to root.

Final decision returns the child with the highest visit count N.
"""

from __future__ import annotations

import math
import random
import time
from typing import Any, Dict, List, Optional

from src.algorithms.common import SearchResult, order_actions
from src.game.state import GameAction, GameState
from src.game.utility import compute_cost_to_target, edge_penalty, normalized_utility


class MCTSNode:
    __slots__ = (
        "state",
        "parent",
        "action",
        "depth",
        "children",
        "untried_actions",
        "visits",
        "total_reward",
    )

    def __init__(
        self,
        state: GameState,
        parent: Optional["MCTSNode"] = None,
        action: Optional[GameAction] = None,
        depth: int = 0,
    ) -> None:
        self.state = state
        self.parent = parent
        self.action = action
        self.depth = depth
        self.children: List["MCTSNode"] = []
        self.untried_actions: List[GameAction] = list(state.legal_actions())
        self.visits: int = 0
        self.total_reward: float = 0.0

    def is_terminal(self) -> bool:
        return self.state.is_terminal()

    def is_fully_expanded(self) -> bool:
        return len(self.untried_actions) == 0

    def ucb1_score(self, exploration_c: float) -> float:
        if self.visits == 0:
            return float("inf")
        if self.parent is None or self.parent.visits == 0:
            return self.total_reward / self.visits
        avg_max_reward = self.total_reward / self.visits
        # Adversarial two-player perspective: MIN chooses moves minimizing MAX's reward
        exploit = avg_max_reward if self.parent.state.to_move == "MAX" else (1.0 - avg_max_reward)
        explore = exploration_c * math.sqrt(math.log(self.parent.visits) / self.visits)
        return exploit + explore


def _select_rollout_action(
    state: GameState,
    policy: str,
    rng: random.Random,
    epsilon: float = 0.2,
    cost_map: Optional[Dict[int, float]] = None,
) -> Optional[GameAction]:
    actions = state.legal_actions()
    if not actions:
        return None
    if policy == "uniform" or len(actions) == 1 or rng.random() < epsilon:
        return rng.choice(actions)
    if state.to_move == "MAX":
        net = state.network
        target = state.target_node
        u = state.current_node

        def h_score(act: GameAction) -> float:
            if getattr(act, "kind", "") == "SWITCH_TARGET":
                return 1e9
            v = act.next_node  # type: ignore[union-attr]
            m = state.get_true_metrics(u, v)
            e = net.edges[(u, v)]
            rem = (
                cost_map.get(v, net.haversine(v, target) * 0.6)
                if cost_map is not None
                else net.haversine(v, target)
            )
            revisit = (state.node_visit_counts.get(v, 0) * 1500.0) if state.node_visit_counts else 0.0
            return edge_penalty(e.length_m, m, state.weights) + 3.0 * rem + revisit

        return min(actions, key=h_score)
    ordered = order_actions(state, actions)
    return rng.choice(ordered[: min(2, len(ordered))])


def mcts_search(
    state: GameState,
    rollouts: int = 100,
    exploration_c: float = 1.414,
    rollout_horizon: int = 8,
    rollout_policy: str = "epsilon_greedy",  # "epsilon_greedy" or "uniform"
    rng: Optional[random.Random] = None,
) -> SearchResult:
    """Runs two-player adversarial MCTS for `rollouts` iterations."""
    t0 = time.perf_counter()
    if rng is None:
        rng = random.Random(42)

    root = MCTSNode(state=state, depth=0)
    if not root.untried_actions:
        return SearchResult(
            algorithm="mcts",
            best_action=None,
            value=normalized_utility(state),
            nodes_visited=1,
            rollout_count=0,
            layers_expanded=0,
            tree_nodes_created=1,
            runtime_ms=0.0,
        )

    bset = frozenset(edge for edge, m in state.true_deltas.items() if m.blocked)
    cost_map = compute_cost_to_target(state.network, state.target_node, bset, state.weights)

    tree_nodes_created = 1
    max_tree_depth = 0
    sim_steps_total = 0

    for _ in range(rollouts):
        node = root

        # 1. Selection
        while not node.is_terminal() and node.is_fully_expanded() and node.children:
            node = max(node.children, key=lambda ch: ch.ucb1_score(exploration_c))

        # 2. Expansion
        if not node.is_terminal() and node.untried_actions:
            act_idx = rng.randrange(len(node.untried_actions))
            action = node.untried_actions.pop(act_idx)
            next_state = node.state.apply_action(action)
            child = MCTSNode(
                state=next_state,
                parent=node,
                action=action,
                depth=node.depth + 1,
            )
            node.children.append(child)
            tree_nodes_created += 1
            if child.depth > max_tree_depth:
                max_tree_depth = child.depth
            node = child

        # 3. Simulation (Two-Player Rollout)
        sim_state = node.state
        sim_steps = 0
        while not sim_state.is_terminal() and sim_steps < rollout_horizon:
            act = _select_rollout_action(sim_state, rollout_policy, rng, cost_map=cost_map)
            if act is None:
                break
            sim_state = sim_state.apply_action(act)
            sim_steps += 1
        sim_steps_total += sim_steps
        reward = normalized_utility(sim_state)

        # 4. Backpropagation
        cur: Optional[MCTSNode] = node
        while cur is not None:
            cur.visits += 1
            cur.total_reward += reward
            cur = cur.parent

    # Final Decision: select most-visited child of root
    best_child = max(
        root.children,
        key=lambda ch: (ch.visits, ch.total_reward / max(1, ch.visits)),
    )
    best_avg = best_child.total_reward / max(1, best_child.visits)

    child_stats: List[Dict[str, Any]] = []
    for ch in sorted(root.children, key=lambda c: c.visits, reverse=True):
        avg_r = ch.total_reward / max(1, ch.visits)
        ucb_val = ch.ucb1_score(exploration_c)
        child_stats.append(
            {
                "action": ch.action.label() if ch.action else "None",
                "visits": ch.visits,
                "total_reward": round(ch.total_reward, 4),
                "avg_reward": round(avg_r, 4),
                "ucb1": round(ucb_val, 4) if math.isfinite(ucb_val) else "inf",
                "selected": ch is best_child,
            }
        )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return SearchResult(
        algorithm="mcts",
        best_action=best_child.action,
        value=round(best_avg, 4),
        nodes_visited=tree_nodes_created + sim_steps_total,
        nodes_expanded=max(0, tree_nodes_created - 1),
        nodes_pruned=0,
        exact_nodes_avoided=0,
        pruning_pct=0.0,
        max_depth_reached=max_tree_depth,
        layers_expanded=max_tree_depth,
        tree_nodes_created=tree_nodes_created,
        rollout_count=rollouts,
        runtime_ms=round(elapsed_ms, 4),
        root_child_stats=child_stats,
    )
