"""
FastAPI Router for CSE 4101 — AI Lab 3: Adversarial Emergency Routing.
Shares the exact Lab 2 Dhaka OSM road network & resource centers.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.dhaka_landmarks import REAL_DHAKA_RESOURCE_CENTERS
from src.algorithms import (
    alphabeta_search,
    compare_minimax_and_alphabeta,
    mcts_search,
    minimax_search,
)
from src.game import (
    DisruptionConfig,
    ObjectiveWeights,
    create_initial_state,
    run_adversarial_episode,
)
from src.network import (
    SCENARIOS,
    SUBGRAPH_SIZES,
    extract_connected_subgraph,
    get_base_network,
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BENCHMARK_DIR = os.path.join(ROOT_DIR, "outputs", "benchmarks")

router = APIRouter(prefix="/api/lab3", tags=["AI Lab 3 — Adversarial Routing"])


class WeightsPayload(BaseModel):
    w_distance: float = 1.0
    w_traffic: float = 1.45
    w_waterlogging: float = 1.35
    w_damage: float = 1.15
    w_safety: float = 1.70

    def to_weights(self) -> ObjectiveWeights:
        return ObjectiveWeights(
            w_distance=self.w_distance,
            w_traffic=self.w_traffic,
            w_waterlogging=self.w_waterlogging,
            w_damage=self.w_damage,
            w_safety=self.w_safety,
        )


class Lab3SimRequest(BaseModel):
    network_size: int = 500
    start_node: Optional[int] = None
    target_node: Optional[int] = None
    vehicle_type: str = "Ambulance"
    scenario: str = "Normal Traffic"
    algorithm: str = "alphabeta"  # "minimax", "alphabeta", "mcts", "compare"
    depth: int = 3
    move_ordering: bool = True
    rollouts: int = 100
    adversary_enabled: bool = True
    disruption_mode: str = "MIXED"  # MIXED, RANDOM, CONGESTION_SPIKE, WATERLOGGING_SURGE, ROAD_BLOCK, FALSE_INFO, NO_DISRUPTION
    traffic_increase_pct: float = 25.0
    waterlogging_increase_pct: float = 20.0
    allow_road_block: bool = True
    allow_false_info: bool = True
    seed: int = 42
    weights: Optional[WeightsPayload] = None


class Lab3InspectRequest(BaseModel):
    network_size: int = 500
    start_node: Optional[int] = None
    target_node: Optional[int] = None
    vehicle_type: str = "Ambulance"
    scenario: str = "Normal Traffic"
    depth: int = 3
    rollouts: int = 100
    adversary_enabled: bool = True
    disruption_mode: str = "MIXED"
    traffic_increase_pct: float = 25.0
    waterlogging_increase_pct: float = 20.0
    seed: int = 42
    weights: Optional[WeightsPayload] = None


def _episode_to_dict(ep) -> Dict[str, Any]:
    return {
        "algorithm": ep.algorithm,
        "scenario": ep.scenario,
        "vehicle_type": ep.vehicle_type,
        "network_size": ep.network_size,
        "adversary_enabled": ep.adversary_enabled,
        "disruption_mode": ep.disruption_mode,
        "reached_goal": ep.reached_goal,
        "start_node": ep.start_node,
        "initial_target": ep.initial_target,
        "final_target": ep.final_target,
        "path": ep.path,
        "path_coords": ep.path_coords,
        "initial_planned_path": ep.initial_planned_path,
        "initial_planned_coords": ep.initial_planned_coords,
        "alternative_routes": ep.alternative_routes,
        "total_distance_m": ep.total_distance_m,
        "avg_road_safety": ep.avg_road_safety,
        "true_cost": ep.true_cost,
        "perceived_cost": ep.perceived_cost,
        "final_utility": ep.final_utility,
        "true_utility": ep.true_utility,
        "perceived_utility": ep.perceived_utility,
        "reroute_count": ep.reroute_count,
        "target_switches": ep.target_switches,
        "total_nodes_visited": ep.total_nodes_visited,
        "total_nodes_expanded": ep.total_nodes_expanded,
        "total_nodes_pruned": ep.total_nodes_pruned,
        "exact_nodes_avoided": ep.exact_nodes_avoided,
        "pruning_pct": ep.pruning_pct,
        "max_depth_reached": ep.max_depth_reached,
        "avg_layers_expanded": ep.avg_layers_expanded,
        "total_rollouts": ep.total_rollouts,
        "avg_mcts_reward": ep.avg_mcts_reward,
        "total_runtime_ms": ep.total_runtime_ms,
        "disrupted_edges": ep.disrupted_edges,
        "spoofed_edges": ep.spoofed_edges,
        "events": [
            {
                "step": ev.step,
                "player": ev.player,
                "action_type": ev.action_type,
                "action_label": ev.action_label,
                "from_node": ev.from_node,
                "to_node": ev.to_node,
                "edge": list(ev.edge) if ev.edge else None,
                "road_name": ev.road_name,
                "perceived_utility": ev.perceived_utility,
                "true_utility": ev.true_utility,
                "nodes_visited": ev.nodes_visited,
                "nodes_expanded": ev.nodes_expanded,
                "nodes_pruned": ev.nodes_pruned,
                "max_depth_reached": ev.max_depth_reached,
                "layers_expanded": ev.layers_expanded,
                "rollout_count": ev.rollout_count,
                "runtime_ms": ev.runtime_ms,
                "details": ev.details,
                "spoof_info": ev.spoof_info,
            }
            for ev in ep.events
        ],
    }


@router.get("/config")
def get_lab3_config() -> Dict[str, Any]:
    net = get_base_network()
    return {
        "base_graph_nodes": len(net.graph.nodes),
        "base_graph_edges": len(net.graph.edges),
        "total_lab2_centers": len(REAL_DHAKA_RESOURCE_CENTERS),
        "total_hospitals": sum(1 for r in REAL_DHAKA_RESOURCE_CENTERS if r.get("category_type") == "Hospital"),
        "network_sizes": list(SUBGRAPH_SIZES),
        "scenarios": list(SCENARIOS),
        "vehicle_types": ["Ambulance", "Fire Brigade"],
        "algorithms": ["minimax", "alphabeta", "mcts", "compare"],
        "disruption_modes": [
            "MIXED",
            "RANDOM",
            "CONGESTION_SPIKE",
            "WATERLOGGING_SURGE",
            "ROAD_BLOCK",
            "FALSE_INFO",
            "NO_DISRUPTION",
        ],
        "rollout_options": [50, 100, 200, 500],
        "depth_options": [2, 3, 4],
        "default_weights": WeightsPayload().model_dump(),
    }


@router.get("/network")
def get_lab3_network(
    size: int = Query(500),
    scenario: str = Query("Normal Traffic"),
    vehicle_type: str = Query("Ambulance"),
) -> Dict[str, Any]:
    if size not in SUBGRAPH_SIZES:
        raise HTTPException(status_code=400, detail=f"size must be one of {SUBGRAPH_SIZES}")
    if scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail=f"scenario must be one of {SCENARIOS}")

    sg = extract_connected_subgraph(size, scenario)
    default_start, default_target, alts = sg.pick_default_mission(vehicle_type)

    center_lookup = {rc["id"]: rc for rc in REAL_DHAKA_RESOURCE_CENTERS}
    candidates: List[Dict[str, Any]] = []
    seen_nodes = set()
    for lm in sg.landmarks:
        nid = lm["node_id"]
        if nid not in seen_nodes:
            seen_nodes.add(nid)
            candidates.append(
                {
                    "node_id": nid,
                    "label": f"{lm['name']} ({lm['area']})",
                    "lat": sg.nodes[nid].lat,
                    "lng": sg.nodes[nid].lng,
                }
            )
    if default_start not in seen_nodes:
        seen_nodes.add(default_start)
        candidates.insert(
            0,
            {
                "node_id": default_start,
                "label": f"Default Incident Node #{default_start}",
                "lat": sg.nodes[default_start].lat,
                "lng": sg.nodes[default_start].lng,
            },
        )
    if len(candidates) < 14:
        all_nids = sorted(sg.nodes.keys())
        step = max(1, len(all_nids) // 12)
        for nid in all_nids[::step]:
            if nid not in seen_nodes and nid != default_target:
                seen_nodes.add(nid)
                candidates.append(
                    {
                        "node_id": nid,
                        "label": f"Dhaka Intersection #{nid}",
                        "lat": sg.nodes[nid].lat,
                        "lng": sg.nodes[nid].lng,
                    }
                )

    road_edges = []
    for (u, v), e in sg.edges.items():
        coords = (
            [[sg.nodes[u].lat, sg.nodes[u].lng], [sg.nodes[v].lat, sg.nodes[v].lng]]
            if size >= 3000
            else [list(pt) for pt in e.coords]
        )
        road_edges.append(
            {
                "u": u,
                "v": v,
                "name": e.name,
                "highway": e.highway,
                "length_m": e.length_m,
                "speed_kph": e.speed_kph,
                "coords": coords,
                "safety": e.safety,
                "congestion": e.congestion,
                "waterlogging": e.waterlogging,
                "damage": e.damage,
                "blocked": e.blocked,
            }
        )

    facilities_out = []
    for f in sg.facilities:
        raw_rc = center_lookup.get(f.id, {})
        inv = raw_rc.get("base_inventory", {})
        resources = {rt: details.get("cap", 0) for rt, details in inv.items()}
        facilities_out.append(
            {
                "id": f.id,
                "name": f.name,
                "category_type": f.category_type,
                "area": f.area,
                "lat": f.lat,
                "lng": f.lng,
                "node_id": f.node_id,
                "resources": resources,
            }
        )

    lats = [n.lat for n in sg.nodes.values()]
    lngs = [n.lng for n in sg.nodes.values()]

    return {
        "network_size": sg.num_nodes,
        "edges_count": sg.num_edges,
        "hospitals_count": len(sg.hospitals()),
        "scenario": scenario,
        "center": [sum(lats) / len(lats), sum(lngs) / len(lngs)],
        "default_start": default_start,
        "default_target": default_target,
        "alternate_targets": alts,
        "facilities": facilities_out,
        "start_candidates": candidates,
        "road_edges": road_edges,
        "sample_nodes": [
            {"node_id": nid, "lat": n.lat, "lng": n.lng}
            for nid, n in list(sg.nodes.items())[: (500 if size >= 1000 else size)]
        ],
    }


@router.post("/simulate")
def simulate_lab3(req: Lab3SimRequest) -> Dict[str, Any]:
    if req.network_size not in SUBGRAPH_SIZES:
        raise HTTPException(status_code=400, detail=f"network_size must be one of {SUBGRAPH_SIZES}")
    if req.scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail=f"scenario must be one of {SCENARIOS}")

    sg = extract_connected_subgraph(req.network_size, req.scenario)
    def_s, def_t, alts = sg.pick_default_mission(req.vehicle_type)
    s_node = req.start_node if (req.start_node in sg.nodes) else def_s
    t_node = req.target_node if (req.target_node in sg.nodes) else def_t
    alt_list = [f.node_id for f in sg.hospitals() if f.node_id != t_node] or alts
    if s_node == t_node:
        raise HTTPException(status_code=400, detail="Start node and destination node must be different.")

    weights = (req.weights or WeightsPayload()).to_weights()
    d_cfg = DisruptionConfig(
        mode="NO_DISRUPTION" if not req.adversary_enabled else req.disruption_mode,
        traffic_increase_pct=req.traffic_increase_pct,
        waterlogging_increase_pct=req.waterlogging_increase_pct,
        allow_road_block=req.allow_road_block,
        allow_false_info=req.allow_false_info,
        seed=req.seed,
    )

    init_state = create_initial_state(
        sg,
        s_node,
        t_node,
        alternate_targets=alt_list,
        vehicle_type=req.vehicle_type,
        adversary_enabled=req.adversary_enabled,
        weights=weights,
        disruption_config=d_cfg,
    )
    cmp = compare_minimax_and_alphabeta(init_state, depth=req.depth, move_ordering=req.move_ordering)

    if req.algorithm == "compare":
        ep_mm = run_adversarial_episode(
            sg, s_node, t_node, alternate_targets=alt_list, vehicle_type=req.vehicle_type,
            algorithm="minimax", depth=req.depth, adversary_enabled=req.adversary_enabled,
            disruption_config=d_cfg, weights=weights, seed=req.seed,
        )
        ep_ab = run_adversarial_episode(
            sg, s_node, t_node, alternate_targets=alt_list, vehicle_type=req.vehicle_type,
            algorithm="alphabeta", depth=req.depth, move_ordering=req.move_ordering,
            adversary_enabled=req.adversary_enabled, disruption_config=d_cfg,
            weights=weights, seed=req.seed,
        )
        ep_mcts = run_adversarial_episode(
            sg, s_node, t_node, alternate_targets=alt_list, vehicle_type=req.vehicle_type,
            algorithm="mcts", rollouts=req.rollouts, adversary_enabled=req.adversary_enabled,
            disruption_config=d_cfg, weights=weights, seed=req.seed,
        )
        avoided = max(0, ep_mm.total_nodes_visited - ep_ab.total_nodes_visited)
        ep_ab.exact_nodes_avoided = avoided
        ep_ab.pruning_pct = round((avoided / ep_mm.total_nodes_visited * 100.0) if ep_mm.total_nodes_visited else 0.0, 2)
        return {
            "mode": "compare",
            "primary": _episode_to_dict(ep_ab),
            "comparisons": [
                _episode_to_dict(ep_mm),
                _episode_to_dict(ep_ab),
                _episode_to_dict(ep_mcts),
            ],
            "root_pruning_check": {
                "minimax_nodes": cmp["minimax"].nodes_visited,
                "alphabeta_nodes": cmp["alphabeta"].nodes_visited,
                "exact_nodes_avoided": cmp["exact_nodes_avoided"],
                "pruning_pct": cmp["pruning_pct"],
                "values_match": cmp["values_match"],
            },
        }

    ep = run_adversarial_episode(
        sg,
        s_node,
        t_node,
        alternate_targets=alt_list,
        vehicle_type=req.vehicle_type,
        algorithm=req.algorithm,
        depth=req.depth,
        move_ordering=req.move_ordering,
        rollouts=req.rollouts,
        adversary_enabled=req.adversary_enabled,
        disruption_config=d_cfg,
        weights=weights,
        seed=req.seed,
    )
    if req.algorithm == "alphabeta":
        ep.exact_nodes_avoided = cmp["exact_nodes_avoided"]
        ep.pruning_pct = cmp["pruning_pct"]

    return {
        "mode": "single",
        "primary": _episode_to_dict(ep),
        "root_pruning_check": {
            "minimax_nodes": cmp["minimax"].nodes_visited,
            "alphabeta_nodes": cmp["alphabeta"].nodes_visited,
            "exact_nodes_avoided": cmp["exact_nodes_avoided"],
            "pruning_pct": cmp["pruning_pct"],
            "values_match": cmp["values_match"],
        },
    }


@router.post("/inspect-decision")
def inspect_lab3_decision(req: Lab3InspectRequest) -> Dict[str, Any]:
    if req.network_size not in SUBGRAPH_SIZES:
        raise HTTPException(status_code=400, detail=f"network_size must be one of {SUBGRAPH_SIZES}")
    sg = extract_connected_subgraph(req.network_size, req.scenario)
    def_s, def_t, alts = sg.pick_default_mission(req.vehicle_type)
    s_node = req.start_node if (req.start_node in sg.nodes) else def_s
    t_node = req.target_node if (req.target_node in sg.nodes) else def_t
    alt_list = [f.node_id for f in sg.hospitals() if f.node_id != t_node] or alts
    weights = (req.weights or WeightsPayload()).to_weights()
    d_cfg = DisruptionConfig(
        mode="NO_DISRUPTION" if not req.adversary_enabled else req.disruption_mode,
        traffic_increase_pct=req.traffic_increase_pct,
        waterlogging_increase_pct=req.waterlogging_increase_pct,
        seed=req.seed,
    )

    state = create_initial_state(
        sg,
        s_node,
        t_node,
        alternate_targets=alt_list,
        vehicle_type=req.vehicle_type,
        adversary_enabled=req.adversary_enabled,
        weights=weights,
        disruption_config=d_cfg,
    )

    mm = minimax_search(state, depth=req.depth)
    ab_unord = alphabeta_search(state, depth=req.depth, move_ordering=False)
    ab_ord = alphabeta_search(state, depth=req.depth, move_ordering=True)
    mcts = mcts_search(state, rollouts=req.rollouts, exploration_c=1.414)

    avoided_u = max(0, mm.nodes_visited - ab_unord.nodes_visited)
    avoided_o = max(0, mm.nodes_visited - ab_ord.nodes_visited)

    return {
        "start_node": s_node,
        "target_node": t_node,
        "depth": req.depth,
        "rollouts": req.rollouts,
        "values_match_unordered": abs(mm.value - ab_unord.value) < 1e-5,
        "values_match_ordered": abs(mm.value - ab_ord.value) < 1e-5,
        "rows": [
            {
                "algorithm": "Minimax (Exhaustive)",
                "best_action": mm.best_action.label() if mm.best_action else "None",
                "value": mm.value,
                "nodes_visited": mm.nodes_visited,
                "nodes_expanded": mm.nodes_expanded,
                "prune_cutoffs": 0,
                "exact_nodes_avoided": 0,
                "pruning_pct": 0.0,
                "depth_or_layers": mm.max_depth_reached,
                "runtime_ms": mm.runtime_ms,
            },
            {
                "algorithm": "Alpha-Beta (Unordered)",
                "best_action": ab_unord.best_action.label() if ab_unord.best_action else "None",
                "value": ab_unord.value,
                "nodes_visited": ab_unord.nodes_visited,
                "nodes_expanded": ab_unord.nodes_expanded,
                "prune_cutoffs": ab_unord.nodes_pruned,
                "exact_nodes_avoided": avoided_u,
                "pruning_pct": round((avoided_u / mm.nodes_visited * 100.0) if mm.nodes_visited else 0.0, 2),
                "depth_or_layers": ab_unord.max_depth_reached,
                "runtime_ms": ab_unord.runtime_ms,
            },
            {
                "algorithm": "Alpha-Beta (Move-Ordered)",
                "best_action": ab_ord.best_action.label() if ab_ord.best_action else "None",
                "value": ab_ord.value,
                "nodes_visited": ab_ord.nodes_visited,
                "nodes_expanded": ab_ord.nodes_expanded,
                "prune_cutoffs": ab_ord.nodes_pruned,
                "exact_nodes_avoided": avoided_o,
                "pruning_pct": round((avoided_o / mm.nodes_visited * 100.0) if mm.nodes_visited else 0.0, 2),
                "depth_or_layers": ab_ord.max_depth_reached,
                "runtime_ms": ab_ord.runtime_ms,
            },
            {
                "algorithm": f"MCTS ({req.rollouts} Iterations)",
                "best_action": mcts.best_action.label() if mcts.best_action else "None",
                "value": mcts.value,
                "nodes_visited": mcts.nodes_visited,
                "nodes_expanded": mcts.nodes_expanded,
                "prune_cutoffs": 0,
                "exact_nodes_avoided": 0,
                "pruning_pct": 0.0,
                "depth_or_layers": mcts.layers_expanded,
                "runtime_ms": mcts.runtime_ms,
            },
        ],
        "minimax_root_children": mm.root_child_stats,
        "mcts_root_children": mcts.root_child_stats,
    }


@router.get("/benchmarks")
def get_lab3_benchmarks() -> Dict[str, Any]:
    charts = [
        {
            "id": "pruning",
            "title": "Minimax vs. Alpha-Beta Pruning (d=2, 3, 4 | 200–3000 Nodes)",
            "url": "/outputs/benchmarks/pruning_comparison.png",
        },
        {
            "id": "scalability",
            "title": "Network Size vs. Runtime & Node Expansion (200–3000 Nodes)",
            "url": "/outputs/benchmarks/scalability_network_sizes.png",
        },
        {
            "id": "mcts",
            "title": "MCTS Iteration Analysis (50, 100, 200, 500 Iterations)",
            "url": "/outputs/benchmarks/mcts_rollouts_analysis.png",
        },
        {
            "id": "scenarios",
            "title": "Environmental Scenarios & Adversarial Disruption Impact",
            "url": "/outputs/benchmarks/scenario_adversarial_impact.png",
        },
    ]
    summary_json = os.path.join(BENCHMARK_DIR, "benchmark_summary.json")
    pruning_csv = os.path.join(BENCHMARK_DIR, "pruning_benchmark.csv")
    data: Dict[str, Any] = {"charts": charts, "pruning": [], "episodes": []}

    if os.path.exists(summary_json):
        with open(summary_json, "r", encoding="utf-8") as f:
            parsed = json.load(f)
            data["pruning"] = parsed.get("pruning", [])
            data["episodes"] = parsed.get("episodes", [])
    elif os.path.exists(pruning_csv):
        data["pruning"] = pd.read_csv(pruning_csv).to_dict(orient="records")

    return data
