"""
Adversarial Emergency Routing Game State & Copy-on-Write Transitions.

Implements the formal sequential two-player game:
  - INITIAL_STATE
  - TO_MOVE(s): "MAX" (Coordinator) vs "MIN" (Disruption Agent)
  - ACTIONS(s): Coordinator moves / target-switch vs 5 Disruption Agent actions
  - RESULT(s, a): Lightweight copy-on-write state transition
  - IS_TERMINAL(s)
  - Configurable ObjectiveWeights & DisruptionConfig
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union

from src.network.dhaka_network import EdgeBase, RoadSubgraph

DISRUPTION_TYPES = (
    "CONGESTION_SPIKE",
    "WATERLOGGING_SURGE",
    "ROAD_BLOCK",
    "FALSE_INFO",
    "NO_DISRUPTION",
)


@dataclass(frozen=True)
class ObjectiveWeights:
    """Configurable weighted objective parameters (Cost = sum w_i * normalized_metric_i)."""
    w_distance: float = 1.0
    w_traffic: float = 1.45
    w_waterlogging: float = 1.35
    w_damage: float = 1.15
    w_safety: float = 1.70

    def cache_key(self) -> Tuple[float, float, float, float, float]:
        return (
            round(self.w_distance, 3),
            round(self.w_traffic, 3),
            round(self.w_waterlogging, 3),
            round(self.w_damage, 3),
            round(self.w_safety, 3),
        )


@dataclass(frozen=True)
class DisruptionConfig:
    """Configurable disruption engine parameters for Phase 2 & 5."""
    mode: str = "MIXED"  # MIXED, RANDOM, CONGESTION_SPIKE, WATERLOGGING_SURGE, ROAD_BLOCK, FALSE_INFO, NO_DISRUPTION
    traffic_increase_pct: float = 25.0
    waterlogging_increase_pct: float = 20.0
    allow_road_block: bool = True
    allow_false_info: bool = True
    seed: int = 42


@dataclass(frozen=True)
class EdgeMetrics:
    congestion: float
    waterlogging: float
    damage: float
    safety: float
    blocked: bool = False


@dataclass(frozen=True)
class SpoofRecord:
    edge: Tuple[int, int]
    perceived: EdgeMetrics
    true: EdgeMetrics
    revealed: bool = False


@dataclass(frozen=True)
class CoordinatorAction:
    kind: str  # "MOVE" or "SWITCH_TARGET"
    next_node: int
    target_node: int

    def label(self) -> str:
        if self.kind == "SWITCH_TARGET":
            return f"SwitchTarget({self.target_node})"
        return f"Move({self.next_node})"


@dataclass(frozen=True)
class DisruptionAction:
    kind: str  # One of DISRUPTION_TYPES
    edge: Optional[Tuple[int, int]] = None
    congestion_delta: float = 0.0
    waterlogging_delta: float = 0.0
    spoof_perceived: Optional[EdgeMetrics] = None
    spoof_true: Optional[EdgeMetrics] = None

    def label(self) -> str:
        if self.kind == "NO_DISRUPTION" or self.edge is None:
            return "NoDisruption"
        return f"{self.kind}({self.edge[0]}->{self.edge[1]})"


GameAction = Union[CoordinatorAction, DisruptionAction]


@dataclass
class GameState:
    network: RoadSubgraph
    current_node: int
    target_node: int
    alternate_targets: Tuple[int, ...]
    vehicle_type: str
    to_move: str  # "MAX" or "MIN"
    path: Tuple[int, ...]
    visited: frozenset[int]
    step_count: int
    max_steps: int
    adversary_enabled: bool
    true_deltas: Dict[Tuple[int, int], EdgeMetrics]
    perceived_deltas: Dict[Tuple[int, int], EdgeMetrics]
    spoofed_edges: Dict[Tuple[int, int], SpoofRecord]
    weights: ObjectiveWeights = field(default_factory=ObjectiveWeights)
    disruption_config: DisruptionConfig = field(default_factory=DisruptionConfig)
    true_cost_accum: float = 0.0
    perceived_cost_accum: float = 0.0
    total_distance_m: float = 0.0
    safety_sum: float = 0.0
    edges_traversed: int = 0
    reroute_count: int = 0
    target_switches: int = 0
    last_action_desc: str = "INIT"
    node_visit_counts: Dict[int, int] = field(default_factory=dict)
    revisit_penalty_accum: float = 0.0

    def get_base_edge(self, u: int, v: int) -> EdgeBase:
        return self.network.edges[(u, v)]

    def get_true_metrics(self, u: int, v: int) -> EdgeMetrics:
        key = (u, v)
        if key in self.true_deltas:
            return self.true_deltas[key]
        e = self.network.edges[key]
        return EdgeMetrics(
            congestion=e.congestion,
            waterlogging=e.waterlogging,
            damage=e.damage,
            safety=e.safety,
            blocked=e.blocked,
        )

    def get_perceived_metrics(self, u: int, v: int) -> EdgeMetrics:
        key = (u, v)
        if key in self.perceived_deltas:
            return self.perceived_deltas[key]
        e = self.network.edges[key]
        return EdgeMetrics(
            congestion=e.congestion,
            waterlogging=e.waterlogging,
            damage=e.damage,
            safety=e.safety,
            blocked=e.blocked,
        )

    def clone_with(
        self,
        *,
        current_node: Optional[int] = None,
        target_node: Optional[int] = None,
        to_move: Optional[str] = None,
        path: Optional[Tuple[int, ...]] = None,
        visited: Optional[frozenset[int]] = None,
        step_count: Optional[int] = None,
        true_deltas: Optional[Dict[Tuple[int, int], EdgeMetrics]] = None,
        perceived_deltas: Optional[Dict[Tuple[int, int], EdgeMetrics]] = None,
        spoofed_edges: Optional[Dict[Tuple[int, int], SpoofRecord]] = None,
        true_cost_accum: Optional[float] = None,
        perceived_cost_accum: Optional[float] = None,
        total_distance_m: Optional[float] = None,
        safety_sum: Optional[float] = None,
        edges_traversed: Optional[int] = None,
        reroute_count: Optional[int] = None,
        target_switches: Optional[int] = None,
        last_action_desc: Optional[str] = None,
        node_visit_counts: Optional[Dict[int, int]] = None,
        revisit_penalty_accum: Optional[float] = None,
    ) -> "GameState":
        return GameState(
            network=self.network,
            current_node=self.current_node if current_node is None else current_node,
            target_node=self.target_node if target_node is None else target_node,
            alternate_targets=self.alternate_targets,
            vehicle_type=self.vehicle_type,
            to_move=self.to_move if to_move is None else to_move,
            path=self.path if path is None else path,
            visited=self.visited if visited is None else visited,
            step_count=self.step_count if step_count is None else step_count,
            max_steps=self.max_steps,
            adversary_enabled=self.adversary_enabled,
            true_deltas=self.true_deltas if true_deltas is None else true_deltas,
            perceived_deltas=self.perceived_deltas if perceived_deltas is None else perceived_deltas,
            spoofed_edges=self.spoofed_edges if spoofed_edges is None else spoofed_edges,
            weights=self.weights,
            disruption_config=self.disruption_config,
            true_cost_accum=self.true_cost_accum if true_cost_accum is None else true_cost_accum,
            perceived_cost_accum=self.perceived_cost_accum if perceived_cost_accum is None else perceived_cost_accum,
            total_distance_m=self.total_distance_m if total_distance_m is None else total_distance_m,
            safety_sum=self.safety_sum if safety_sum is None else safety_sum,
            edges_traversed=self.edges_traversed if edges_traversed is None else edges_traversed,
            reroute_count=self.reroute_count if reroute_count is None else reroute_count,
            target_switches=self.target_switches if target_switches is None else target_switches,
            last_action_desc=self.last_action_desc if last_action_desc is None else last_action_desc,
            node_visit_counts=self.node_visit_counts if node_visit_counts is None else node_visit_counts,
            revisit_penalty_accum=self.revisit_penalty_accum if revisit_penalty_accum is None else revisit_penalty_accum,
        )

    def coordinator_actions(self, allow_target_switch: bool = True) -> List[CoordinatorAction]:
        """Legal actions for MAX (Coordinator Agent) based on perceived_state."""
        if self.current_node == self.target_node:
            return []
        u = self.current_node
        moves: List[CoordinatorAction] = []
        for v in self.network.out_neighbors.get(u, ()):
            if v in self.visited:
                continue
            pm = self.get_perceived_metrics(u, v)
            if pm.blocked:
                continue
            moves.append(CoordinatorAction(kind="MOVE", next_node=v, target_node=self.target_node))

        if allow_target_switch and self.target_switches == 0 and self.alternate_targets:
            all_blocked_or_severe = (len(moves) == 0) or all(
                self.get_perceived_metrics(u, m.next_node).congestion >= 85.0
                and self.get_perceived_metrics(u, m.next_node).waterlogging >= 65.0
                for m in moves
            )
            if all_blocked_or_severe:
                for alt in self.alternate_targets:
                    if alt != self.target_node and alt not in self.visited:
                        moves.append(
                            CoordinatorAction(kind="SWITCH_TARGET", next_node=u, target_node=alt)
                        )
        return moves

    def disruption_actions(self, max_frontier_edges: int = 2) -> List[DisruptionAction]:
        """
        Legal actions for MIN (Disruption Agent) respecting DisruptionConfig.
        When adversary_enabled is False or mode == NO_DISRUPTION, returns only NO_DISRUPTION.
        """
        cfg = self.disruption_config
        if not self.adversary_enabled or cfg.mode == "NO_DISRUPTION" or self.current_node == self.target_node:
            return [DisruptionAction(kind="NO_DISRUPTION")]

        u = self.current_node
        candidates: List[Tuple[float, Tuple[int, int]]] = []
        for v in self.network.out_neighbors.get(u, ()):
            if v in self.visited:
                continue
            tm = self.get_true_metrics(u, v)
            if tm.blocked:
                continue
            dist_v = self.network.haversine(v, self.target_node)
            candidates.append((dist_v, (u, v)))

        candidates.sort(key=lambda item: (item[0], item[1]))
        frontier = [edge for _, edge in candidates[:max_frontier_edges]]

        actions: List[DisruptionAction] = []
        if frontier:
            primary = frontier[0]
            tm_p = self.get_true_metrics(*primary)
            pm_p = self.get_perceived_metrics(*primary)

            allow_all = cfg.mode in ("MIXED", "RANDOM")
            # 1. Complete Road Block (only when >= 2 unblocked exits exist)
            if (allow_all or cfg.mode == "ROAD_BLOCK") and cfg.allow_road_block:
                if not tm_p.blocked and len(candidates) >= 2:
                    actions.append(DisruptionAction(kind="ROAD_BLOCK", edge=primary))

            # 2. Traffic Congestion Spike
            if allow_all or cfg.mode == "CONGESTION_SPIKE":
                actions.append(
                    DisruptionAction(
                        kind="CONGESTION_SPIKE",
                        edge=primary,
                        congestion_delta=cfg.traffic_increase_pct,
                    )
                )

            # 3. Waterlogging Surge
            if allow_all or cfg.mode == "WATERLOGGING_SURGE":
                actions.append(
                    DisruptionAction(
                        kind="WATERLOGGING_SURGE",
                        edge=primary,
                        waterlogging_delta=cfg.waterlogging_increase_pct,
                    )
                )

            # 4. False Information / Spoofing
            if (allow_all or cfg.mode == "FALSE_INFO") and cfg.allow_false_info:
                spoof_true = EdgeMetrics(
                    congestion=max(tm_p.congestion, 78.0),
                    waterlogging=max(tm_p.waterlogging, 55.0),
                    damage=max(tm_p.damage, 42.0),
                    safety=min(tm_p.safety, 24.0),
                    blocked=False,
                )
                spoof_perceived = EdgeMetrics(
                    congestion=min(pm_p.congestion, 16.0),
                    waterlogging=min(pm_p.waterlogging, 5.0),
                    damage=min(pm_p.damage, 5.0),
                    safety=max(pm_p.safety, 92.0),
                    blocked=False,
                )
                actions.append(
                    DisruptionAction(
                        kind="FALSE_INFO",
                        edge=primary,
                        spoof_perceived=spoof_perceived,
                        spoof_true=spoof_true,
                    )
                )

            if len(frontier) > 1 and (allow_all or cfg.mode == "CONGESTION_SPIKE"):
                secondary = frontier[1]
                actions.append(
                    DisruptionAction(
                        kind="CONGESTION_SPIKE",
                        edge=secondary,
                        congestion_delta=cfg.traffic_increase_pct,
                    )
                )

        actions.append(DisruptionAction(kind="NO_DISRUPTION"))
        return actions

    def legal_actions(self) -> List[GameAction]:
        if self.to_move == "MAX":
            return list(self.coordinator_actions())
        return list(self.disruption_actions())

    def is_terminal(self) -> bool:
        if self.current_node == self.target_node:
            return True
        if self.step_count >= self.max_steps:
            return True
        if self.to_move == "MAX" and len(self.coordinator_actions()) == 0:
            return True
        return False

    def apply_action(self, action: GameAction) -> "GameState":
        """Pure RESULT(s, a) transition using copy-on-write deltas."""
        from src.game.utility import edge_penalty

        if isinstance(action, CoordinatorAction):
            if action.kind == "SWITCH_TARGET":
                return self.clone_with(
                    target_node=action.target_node,
                    to_move="MIN" if self.adversary_enabled else "MAX",
                    step_count=self.step_count + 1,
                    reroute_count=self.reroute_count + 1,
                    target_switches=self.target_switches + 1,
                    last_action_desc=action.label(),
                )

            u, v = self.current_node, action.next_node
            e = self.get_base_edge(u, v)
            tm = self.get_true_metrics(u, v)
            pm = self.get_perceived_metrics(u, v)

            true_step_cost = edge_penalty(e.length_m, tm, self.weights)
            perc_step_cost = edge_penalty(e.length_m, pm, self.weights)

            new_perceived = self.perceived_deltas
            new_spoofs = self.spoofed_edges
            if (u, v) in self.spoofed_edges and not self.spoofed_edges[(u, v)].revealed:
                new_perceived = dict(self.perceived_deltas)
                new_perceived[(u, v)] = tm
                new_spoofs = dict(self.spoofed_edges)
                old_rec = new_spoofs[(u, v)]
                new_spoofs[(u, v)] = SpoofRecord(
                    edge=old_rec.edge,
                    perceived=old_rec.perceived,
                    true=old_rec.true,
                    revealed=True,
                )

            vc_v = self.node_visit_counts.get(v, 0) if self.node_visit_counts else 0
            extra_revisit = (vc_v * vc_v * 1500.0) if vc_v > 0 else 0.0

            return self.clone_with(
                current_node=v,
                to_move="MIN" if self.adversary_enabled else "MAX",
                path=self.path + (v,),
                visited=self.visited | {v},
                step_count=self.step_count + 1,
                perceived_deltas=new_perceived,
                spoofed_edges=new_spoofs,
                true_cost_accum=self.true_cost_accum + true_step_cost,
                perceived_cost_accum=self.perceived_cost_accum + perc_step_cost,
                total_distance_m=self.total_distance_m + e.length_m,
                safety_sum=self.safety_sum + tm.safety,
                edges_traversed=self.edges_traversed + 1,
                last_action_desc=action.label(),
                revisit_penalty_accum=self.revisit_penalty_accum + extra_revisit,
            )

        # DisruptionAction (MIN's turn)
        if action.kind == "NO_DISRUPTION" or action.edge is None:
            return self.clone_with(
                to_move="MAX",
                step_count=self.step_count + 1,
                last_action_desc=action.label(),
            )

        edge = action.edge
        tm = self.get_true_metrics(*edge)
        pm = self.get_perceived_metrics(*edge)
        new_true = dict(self.true_deltas)
        new_perc = dict(self.perceived_deltas)
        new_spoofs = dict(self.spoofed_edges)

        if action.kind == "CONGESTION_SPIKE":
            delta = action.congestion_delta if action.congestion_delta > 0 else 25.0
            updated = EdgeMetrics(
                congestion=min(100.0, tm.congestion + delta),
                waterlogging=tm.waterlogging,
                damage=tm.damage,
                safety=tm.safety,
                blocked=tm.blocked,
            )
            new_true[edge] = updated
            new_perc[edge] = EdgeMetrics(
                congestion=min(100.0, pm.congestion + delta),
                waterlogging=pm.waterlogging,
                damage=pm.damage,
                safety=pm.safety,
                blocked=pm.blocked,
            )
        elif action.kind == "WATERLOGGING_SURGE":
            delta = action.waterlogging_delta if action.waterlogging_delta > 0 else 20.0
            updated = EdgeMetrics(
                congestion=tm.congestion,
                waterlogging=min(100.0, tm.waterlogging + delta),
                damage=min(100.0, tm.damage + 5.0),
                safety=max(5.0, tm.safety - 6.0),
                blocked=tm.blocked,
            )
            new_true[edge] = updated
            new_perc[edge] = EdgeMetrics(
                congestion=pm.congestion,
                waterlogging=min(100.0, pm.waterlogging + delta),
                damage=min(100.0, pm.damage + 5.0),
                safety=max(5.0, pm.safety - 6.0),
                blocked=pm.blocked,
            )
        elif action.kind == "ROAD_BLOCK":
            updated = EdgeMetrics(
                congestion=100.0,
                waterlogging=tm.waterlogging,
                damage=max(tm.damage, 85.0),
                safety=min(tm.safety, 10.0),
                blocked=True,
            )
            new_true[edge] = updated
            new_perc[edge] = updated
        elif action.kind == "FALSE_INFO":
            s_true = action.spoof_true or EdgeMetrics(
                congestion=max(tm.congestion, 78.0),
                waterlogging=max(tm.waterlogging, 55.0),
                damage=max(tm.damage, 42.0),
                safety=min(tm.safety, 24.0),
                blocked=False,
            )
            s_perc = action.spoof_perceived or EdgeMetrics(
                congestion=min(pm.congestion, 16.0),
                waterlogging=min(pm.waterlogging, 5.0),
                damage=min(pm.damage, 5.0),
                safety=max(pm.safety, 92.0),
                blocked=False,
            )
            new_true[edge] = s_true
            new_perc[edge] = s_perc
            new_spoofs[edge] = SpoofRecord(
                edge=edge,
                perceived=s_perc,
                true=s_true,
                revealed=False,
            )

        return self.clone_with(
            to_move="MAX",
            step_count=self.step_count + 1,
            true_deltas=new_true,
            perceived_deltas=new_perc,
            spoofed_edges=new_spoofs,
            last_action_desc=action.label(),
        )


def create_initial_state(
    network: RoadSubgraph,
    start_node: int,
    target_node: int,
    alternate_targets: Optional[List[int]] = None,
    vehicle_type: str = "Ambulance",
    adversary_enabled: bool = True,
    max_steps: int = 240,
    weights: Optional[ObjectiveWeights] = None,
    disruption_config: Optional[DisruptionConfig] = None,
) -> GameState:
    cfg = disruption_config or DisruptionConfig()
    adv = adversary_enabled and (cfg.mode != "NO_DISRUPTION")
    return GameState(
        network=network,
        current_node=start_node,
        target_node=target_node,
        alternate_targets=tuple(alternate_targets or ()),
        vehicle_type=vehicle_type,
        to_move="MAX",
        path=(start_node,),
        visited=frozenset({start_node}),
        step_count=0,
        max_steps=max_steps,
        adversary_enabled=adv,
        true_deltas={},
        perceived_deltas={},
        spoofed_edges={},
        weights=weights or ObjectiveWeights(),
        disruption_config=cfg,
    )
