"""Automated verification suite for CSE 4101 — AI Lab 3."""

from __future__ import annotations

import os
import sys

import networkx as nx
import pytest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.algorithms import (
    alphabeta_search,
    compare_minimax_and_alphabeta,
    mcts_search,
    minimax_search,
)
from src.game import (
    DISRUPTION_TYPES,
    CoordinatorAction,
    DisruptionAction,
    EdgeMetrics,
    create_initial_state,
    run_adversarial_episode,
)
from src.network import SUBGRAPH_SIZES, EdgeBase, FacilityNode, NodeInfo, RoadSubgraph, extract_connected_subgraph


def _build_two_branch_safety_graph() -> RoadSubgraph:
    """
    Creates a tiny deterministic 4-node diamond road graph where both branches
    (0->1->3 and 0->2->3) have IDENTICAL distance, congestion, waterlogging,
    and damage, differing ONLY in Road Safety (88 vs 22).
    """
    nodes = {
        0: NodeInfo(0, 23.7400, 90.3900),
        1: NodeInfo(1, 23.7420, 90.3920),
        2: NodeInfo(2, 23.7380, 90.3920),
        3: NodeInfo(3, 23.7400, 90.3950),
    }

    def mk_edge(u: int, v: int, safety: float) -> EdgeBase:
        return EdgeBase(
            u=u,
            v=v,
            length_m=300.0,
            speed_kph=35.0,
            name=f"Road-{u}-{v}",
            highway="secondary",
            coords=((nodes[u].lat, nodes[u].lng), (nodes[v].lat, nodes[v].lng)),
            congestion=25.0,
            waterlogging=5.0,
            damage=10.0,
            safety=safety,
            blocked=False,
        )

    edges = {
        (0, 1): mk_edge(0, 1, safety=90.0),  # Safe corridor
        (1, 3): mk_edge(1, 3, safety=90.0),
        (0, 2): mk_edge(0, 2, safety=20.0),  # Unsafe corridor (same dist & traffic!)
        (2, 3): mk_edge(2, 3, safety=20.0),
        (3, 0): mk_edge(3, 0, safety=80.0),
    }
    return RoadSubgraph(
        size_target=4,
        scenario="Normal Traffic",
        nodes=nodes,
        edges=edges,
        facilities=[FacilityNode("H1", "Test Hospital", "Hospital", "Dhaka", 23.74, 90.395, 3)],
        landmarks=[],
    )


def test_deterministic_connected_subgraphs():
    """All 4 benchmark subgraphs must match exact target sizes and be strongly connected."""
    for sz in SUBGRAPH_SIZES:
        sg = extract_connected_subgraph(sz, "Normal Traffic")
        assert sg.num_nodes == sz
        assert sg.num_edges > sz
        assert len(sg.hospitals()) >= 2
        assert len(sg.fire_stations()) >= 1
        g_check = nx.DiGraph()
        g_check.add_nodes_from(sg.nodes.keys())
        g_check.add_edges_from(sg.edges.keys())
        assert nx.is_strongly_connected(g_check)


def test_alphabeta_matches_minimax_and_prunes():
    """Alpha-Beta must return exact same minimax value & prune nodes (>0) vs Minimax."""
    sg = extract_connected_subgraph(200, "Normal Traffic")
    s, t, alts = sg.pick_default_mission("Ambulance")
    init = create_initial_state(sg, s, t, alternate_targets=alts, adversary_enabled=True)

    # Check both unordered and ordered Alpha-Beta at depth 3 and 4
    for depth in (3, 4):
        cmp_ord = compare_minimax_and_alphabeta(init, depth=depth, move_ordering=True)
        assert cmp_ord["values_match"], f"Value mismatch at depth={depth}"
        assert cmp_ord["exact_nodes_avoided"] > 0
        assert cmp_ord["alphabeta"].nodes_pruned > 0
        assert cmp_ord["pruning_pct"] > 0.0

        mm = minimax_search(init, depth=depth)
        ab_unord = alphabeta_search(init, depth=depth, move_ordering=False)
        assert abs(mm.value - ab_unord.value) < 1e-5
        assert mm.best_action == ab_unord.best_action


def test_all_five_disruption_actions():
    """All 5 Disruption Agent actions mutate true_state / perceived_state as specified."""
    sg = extract_connected_subgraph(200, "Normal Traffic")
    s, t, alts = sg.pick_default_mission("Ambulance")
    # Pick a 2+ exit intersection node so ROAD_BLOCK is legal
    branch_node = next(n for n in sg.nodes if len(sg.out_neighbors[n]) >= 2 and n != t)
    min_state = create_initial_state(sg, branch_node, t, alternate_targets=alts, adversary_enabled=True)
    min_state = min_state.clone_with(to_move="MIN")
    assert min_state.to_move == "MIN"

    actions = min_state.disruption_actions()
    kinds = {a.kind for a in actions}
    for req_kind in DISRUPTION_TYPES:
        assert req_kind in kinds, f"Missing disruption kind {req_kind}"

    for act in actions:
        nxt = min_state.apply_action(act)
        assert nxt.to_move == "MAX"
        if act.kind == "NO_DISRUPTION":
            assert nxt.true_deltas == min_state.true_deltas
            assert nxt.perceived_deltas == min_state.perceived_deltas
            continue

        assert act.edge is not None
        u, v = act.edge
        base = min_state.get_true_metrics(u, v)
        tm = nxt.get_true_metrics(u, v)
        pm = nxt.get_perceived_metrics(u, v)

        if act.kind == "CONGESTION_SPIKE":
            assert tm.congestion >= base.congestion
            assert tm.congestion <= 100.0
        elif act.kind == "WATERLOGGING_SURGE":
            assert tm.waterlogging >= base.waterlogging
            assert tm.waterlogging <= 100.0
        elif act.kind == "ROAD_BLOCK":
            assert tm.blocked is True
            assert pm.blocked is True
        elif act.kind == "FALSE_INFO":
            assert pm != tm
            assert pm.congestion < tm.congestion
            assert pm.safety > tm.safety
            assert (u, v) in nxt.spoofed_edges
            assert nxt.spoofed_edges[(u, v)].revealed is False
            # Traversing the spoofed edge reveals true state
            after_traverse = nxt.apply_action(CoordinatorAction(kind="MOVE", next_node=v, target_node=t))
            assert after_traverse.spoofed_edges[(u, v)].revealed is True
            assert after_traverse.get_perceived_metrics(u, v) == tm
            assert after_traverse.true_cost_accum > after_traverse.perceived_cost_accum


def test_road_safety_affects_route_selection():
    """When distance and traffic are equal, all algorithms select the safer road."""
    sg = _build_two_branch_safety_graph()
    state = create_initial_state(sg, start_node=0, target_node=3, adversary_enabled=False)

    mm = minimax_search(state, depth=2)
    ab = alphabeta_search(state, depth=2, move_ordering=True)
    mcts = mcts_search(state, rollouts=100)

    assert isinstance(mm.best_action, CoordinatorAction) and mm.best_action.next_node == 1
    assert isinstance(ab.best_action, CoordinatorAction) and ab.best_action.next_node == 1
    assert isinstance(mcts.best_action, CoordinatorAction) and mcts.best_action.next_node == 1


def test_mcts_rollout_budgets_and_steps():
    """MCTS executes Selection, Expansion, Simulation, Backprop and respects 50/100/200 rollouts."""
    sg = extract_connected_subgraph(200, "Heavy Rainfall")
    s, t, alts = sg.pick_default_mission("Fire Brigade")
    init = create_initial_state(sg, s, t, alternate_targets=alts, vehicle_type="Fire Brigade", adversary_enabled=True)

    for budget in (50, 100, 200):
        res = mcts_search(init, rollouts=budget, exploration_c=1.414)
        assert res.best_action is not None
        assert res.rollout_count == budget
        assert res.layers_expanded >= 1
        assert res.tree_nodes_created >= 2
        assert len(res.root_child_stats) >= 1
        total_child_visits = sum(c["visits"] for c in res.root_child_stats)
        assert total_child_visits == budget
        # Most-visited child must be marked selected
        top = max(res.root_child_stats, key=lambda c: c["visits"])
        assert top["selected"] is True


def test_full_adversarial_episode_completes():
    """End-to-end episode completes on real Dhaka network under active disruption."""
    sg = extract_connected_subgraph(200, "Normal Traffic")
    s, t, alts = sg.pick_default_mission("Ambulance")
    ep = run_adversarial_episode(sg, s, t, alternate_targets=alts, algorithm="alphabeta", depth=3, adversary_enabled=True)
    assert ep.reached_goal is True
    assert ep.total_distance_m > 0
    assert ep.avg_road_safety > 0
    assert len(ep.disrupted_edges) > 0


def test_fastapi_dashboard_endpoints():
    """Verifies FastAPI endpoints respond cleanly with valid payloads."""
    from fastapi.testclient import TestClient
    from app import app

    client = TestClient(app)
    r_cfg = client.get("/api/config")
    assert r_cfg.status_code == 200
    assert r_cfg.json()["base_graph_nodes"] >= 24000

    r_net = client.get("/api/network?size=200&scenario=Normal+Traffic&vehicle_type=Ambulance")
    assert r_net.status_code == 200
    net_json = r_net.json()
    assert net_json["network_size"] == 200
    assert len(net_json["facilities"]) >= 3

    r_sim = client.post(
        "/api/simulate",
        json={
            "network_size": 200,
            "vehicle_type": "Ambulance",
            "scenario": "Normal Traffic",
            "algorithm": "alphabeta",
            "depth": 3,
            "move_ordering": True,
            "adversary_enabled": True,
        },
    )
    assert r_sim.status_code == 200
    sim_json = r_sim.json()
    assert sim_json["primary"]["reached_goal"] is True
    assert sim_json["root_pruning_check"]["values_match"] is True

    r_insp = client.post(
        "/api/inspect-decision",
        json={"network_size": 200, "depth": 3, "rollouts": 50},
    )
    assert r_insp.status_code == 200
    assert r_insp.json()["values_match_ordered"] is True
    assert len(r_insp.json()["mcts_root_children"]) >= 1

