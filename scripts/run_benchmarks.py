#!/usr/bin/env python3
"""
Offline Benchmark Runner & High-Resolution Chart Generator for AI Lab 3.

Runs reproducible experiments across:
  - Network sizes: 200, 500, 1000, 3000 nodes (connected Dhaka OSM subgraphs)
  - Search depths: 2, 3, 4 (Minimax vs Unordered Alpha-Beta vs Ordered Alpha-Beta)
  - MCTS iteration counts: 50, 100, 200, 500 iterations
  - Environmental scenarios: Normal Traffic, Heavy Traffic, Heavy Rainfall (Baseline vs Active Disruption)

Generates:
  - outputs/benchmarks/pruning_comparison.png
  - outputs/benchmarks/scalability_network_sizes.png
  - outputs/benchmarks/mcts_rollouts_analysis.png
  - outputs/benchmarks/scenario_adversarial_impact.png
  - outputs/benchmarks/benchmark_summary.csv
  - outputs/benchmarks/pruning_benchmark.csv
  - outputs/benchmarks/benchmark_summary.json
"""

from __future__ import annotations

import json
import os
import sys
import time
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.algorithms import alphabeta_search, minimax_search
from src.game import create_initial_state, run_adversarial_episode
from src.network import SCENARIOS, SUBGRAPH_SIZES, extract_connected_subgraph

OUT_DIR = os.path.join(ROOT_DIR, "outputs", "benchmarks")

plt.rcParams.update(
    {
        "figure.facecolor": "#0f172a",
        "axes.facecolor": "#1e293b",
        "axes.edgecolor": "#475569",
        "axes.labelcolor": "#e2e8f0",
        "text.color": "#e2e8f0",
        "xtick.color": "#cbd5e1",
        "ytick.color": "#cbd5e1",
        "grid.color": "#334155",
        "grid.alpha": 0.6,
        "legend.facecolor": "#1e293b",
        "legend.edgecolor": "#475569",
        "font.size": 10,
    }
)


def _pick_multi_exit_decision_states(sg) -> List[Any]:
    s, t, alts = sg.pick_default_mission("Ambulance")
    branch_nodes = [
        n for n in sg.nodes
        if n != t and len(sg.out_neighbors[n]) >= 2 and sg.haversine(n, t) >= 450.0
    ]
    branch_nodes.sort(key=lambda n: (abs(sg.haversine(n, t) - 1000.0), n))
    chosen = branch_nodes[:3] if len(branch_nodes) >= 3 else [s]
    return [
        create_initial_state(sg, node, t, alternate_targets=alts, adversary_enabled=True)
        for node in chosen
    ]


def benchmark_pruning() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for sz in SUBGRAPH_SIZES:
        sg = extract_connected_subgraph(sz, "Normal Traffic")
        states = _pick_multi_exit_decision_states(sg)
        for d in (2, 3, 4):
            mm_nodes, ab_u_nodes, ab_o_nodes = [], [], []
            mm_exp, ab_u_exp, ab_o_exp = [], [], []
            mm_ms, ab_u_ms, ab_o_ms = [], [], []
            ab_u_cutoffs, ab_o_cutoffs = [], []
            for st in states:
                mm = minimax_search(st, depth=d)
                ab_u = alphabeta_search(st, depth=d, move_ordering=False)
                ab_o = alphabeta_search(st, depth=d, move_ordering=True)
                assert abs(mm.value - ab_u.value) < 1e-4, f"Mismatch at N={sz}, d={d}"
                assert abs(mm.value - ab_o.value) < 1e-4, f"Ordered mismatch at N={sz}, d={d}"
                mm_nodes.append(mm.nodes_visited)
                ab_u_nodes.append(ab_u.nodes_visited)
                ab_o_nodes.append(ab_o.nodes_visited)
                mm_exp.append(mm.nodes_expanded)
                ab_u_exp.append(ab_u.nodes_expanded)
                ab_o_exp.append(ab_o.nodes_expanded)
                mm_ms.append(mm.runtime_ms)
                ab_u_ms.append(ab_u.runtime_ms)
                ab_o_ms.append(ab_o.runtime_ms)
                ab_u_cutoffs.append(ab_u.nodes_pruned)
                ab_o_cutoffs.append(ab_o.nodes_pruned)

            avg_mm = float(np.mean(mm_nodes))
            avg_abu = float(np.mean(ab_u_nodes))
            avg_abo = float(np.mean(ab_o_nodes))
            avoided_u = max(0.0, avg_mm - avg_abu)
            avoided_o = max(0.0, avg_mm - avg_abo)
            rows.append(
                {
                    "network_size": sz,
                    "depth": d,
                    "minimax_nodes": round(avg_mm, 1),
                    "ab_unordered_nodes": round(avg_abu, 1),
                    "ab_ordered_nodes": round(avg_abo, 1),
                    "minimax_expanded": round(float(np.mean(mm_exp)), 1),
                    "ab_unordered_expanded": round(float(np.mean(ab_u_exp)), 1),
                    "ab_ordered_expanded": round(float(np.mean(ab_o_exp)), 1),
                    "exact_pruned_unordered": round(avoided_u, 1),
                    "exact_pruned_ordered": round(avoided_o, 1),
                    "pruning_pct_unordered": round((avoided_u / avg_mm * 100.0) if avg_mm else 0.0, 2),
                    "pruning_pct_ordered": round((avoided_o / avg_mm * 100.0) if avg_mm else 0.0, 2),
                    "cutoffs_unordered": round(float(np.mean(ab_u_cutoffs)), 1),
                    "cutoffs_ordered": round(float(np.mean(ab_o_cutoffs)), 1),
                    "minimax_ms": round(float(np.mean(mm_ms)), 3),
                    "ab_unordered_ms": round(float(np.mean(ab_u_ms)), 3),
                    "ab_ordered_ms": round(float(np.mean(ab_o_ms)), 3),
                }
            )
    return pd.DataFrame(rows)


def benchmark_scalability() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for sz in SUBGRAPH_SIZES:
        sg = extract_connected_subgraph(sz, "Normal Traffic")
        s, t, alts = sg.pick_default_mission("Ambulance")
        for alg in ("minimax", "alphabeta", "mcts"):
            ep = run_adversarial_episode(
                sg,
                s,
                t,
                alternate_targets=alts,
                vehicle_type="Ambulance",
                algorithm=alg,
                depth=3,
                move_ordering=True,
                rollouts=100,
                adversary_enabled=True,
            )
            rows.append(
                {
                    "benchmark_group": "scalability",
                    "network_size": sz,
                    "scenario": "Normal Traffic",
                    "adversary_enabled": True,
                    "algorithm": alg,
                    "depth_or_rollouts": 100 if alg == "mcts" else 3,
                    "reached_goal": ep.reached_goal,
                    "steps": max(0, len(ep.path) - 1),
                    "route_distance_m": ep.total_distance_m,
                    "avg_road_safety": ep.avg_road_safety,
                    "true_cost": ep.true_cost,
                    "perceived_cost": ep.perceived_cost,
                    "final_utility": ep.final_utility,
                    "true_utility": ep.true_utility,
                    "perceived_utility": ep.perceived_utility,
                    "reroute_count": ep.reroute_count,
                    "nodes_visited": ep.total_nodes_visited,
                    "nodes_expanded": ep.total_nodes_expanded,
                    "nodes_pruned": ep.total_nodes_pruned,
                    "max_depth_reached": ep.max_depth_reached,
                    "layers_expanded": ep.avg_layers_expanded,
                    "total_rollouts": ep.total_rollouts,
                    "avg_mcts_reward": ep.avg_mcts_reward,
                    "runtime_ms": ep.total_runtime_ms,
                }
            )
    return pd.DataFrame(rows)


def benchmark_mcts_rollouts() -> pd.DataFrame:
    """Part 3: MCTS sensitivity across 50, 100, 200, 500 iterations & 200-3000 nodes."""
    rows: List[Dict[str, Any]] = []
    for sz in SUBGRAPH_SIZES:
        sg = extract_connected_subgraph(sz, "Normal Traffic")
        s, t, alts = sg.pick_default_mission("Ambulance")
        for budget in (50, 100, 200, 500):
            ep = run_adversarial_episode(
                sg,
                s,
                t,
                alternate_targets=alts,
                vehicle_type="Ambulance",
                algorithm="mcts",
                rollouts=budget,
                adversary_enabled=True,
                seed=42,
            )
            rows.append(
                {
                    "benchmark_group": "mcts_rollouts",
                    "network_size": sz,
                    "scenario": "Normal Traffic",
                    "adversary_enabled": True,
                    "algorithm": f"mcts_{budget}",
                    "depth_or_rollouts": budget,
                    "reached_goal": ep.reached_goal,
                    "steps": max(0, len(ep.path) - 1),
                    "route_distance_m": ep.total_distance_m,
                    "avg_road_safety": ep.avg_road_safety,
                    "true_cost": ep.true_cost,
                    "perceived_cost": ep.perceived_cost,
                    "final_utility": ep.final_utility,
                    "true_utility": ep.true_utility,
                    "perceived_utility": ep.perceived_utility,
                    "reroute_count": ep.reroute_count,
                    "nodes_visited": ep.total_nodes_visited,
                    "nodes_expanded": ep.total_nodes_expanded,
                    "nodes_pruned": 0,
                    "max_depth_reached": ep.max_depth_reached,
                    "layers_expanded": ep.avg_layers_expanded,
                    "total_rollouts": ep.total_rollouts,
                    "avg_mcts_reward": ep.avg_mcts_reward,
                    "runtime_ms": ep.total_runtime_ms,
                }
            )
    return pd.DataFrame(rows)


def benchmark_scenarios() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    sz = 500
    for scen in SCENARIOS:
        sg = extract_connected_subgraph(sz, scen)
        s, t, alts = sg.pick_default_mission("Ambulance")
        for adv in (False, True):
            ep = run_adversarial_episode(
                sg,
                s,
                t,
                alternate_targets=alts,
                vehicle_type="Ambulance",
                algorithm="alphabeta",
                depth=3,
                move_ordering=True,
                adversary_enabled=adv,
            )
            rows.append(
                {
                    "benchmark_group": "scenario_adversarial",
                    "network_size": sz,
                    "scenario": scen,
                    "adversary_enabled": adv,
                    "algorithm": "alphabeta",
                    "depth_or_rollouts": 3,
                    "reached_goal": ep.reached_goal,
                    "steps": max(0, len(ep.path) - 1),
                    "route_distance_m": ep.total_distance_m,
                    "avg_road_safety": ep.avg_road_safety,
                    "true_cost": ep.true_cost,
                    "perceived_cost": ep.perceived_cost,
                    "final_utility": ep.final_utility,
                    "true_utility": ep.true_utility,
                    "perceived_utility": ep.perceived_utility,
                    "reroute_count": ep.reroute_count,
                    "nodes_visited": ep.total_nodes_visited,
                    "nodes_expanded": ep.total_nodes_expanded,
                    "nodes_pruned": ep.total_nodes_pruned,
                    "max_depth_reached": ep.max_depth_reached,
                    "layers_expanded": ep.avg_layers_expanded,
                    "total_rollouts": 0,
                    "avg_mcts_reward": 0.0,
                    "runtime_ms": ep.total_runtime_ms,
                }
            )
    return pd.DataFrame(rows)


def plot_pruning_comparison(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), dpi=180)
    depths = sorted(df["depth"].unique())
    sizes = sorted(df["network_size"].unique())

    d4 = df[df["depth"] == 4].sort_values("network_size")
    x = np.arange(len(sizes))
    w = 0.26
    axes[0].bar(x - w, d4["minimax_nodes"], width=w, label="Minimax (Exhaustive)", color="#f87171")
    axes[0].bar(x, d4["ab_unordered_nodes"], width=w, label="Alpha-Beta (Unordered)", color="#fbbf24")
    axes[0].bar(x + w, d4["ab_ordered_nodes"], width=w, label="Alpha-Beta (Move-Ordered)", color="#34d399")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([f"{s} nodes" for s in sizes])
    axes[0].set_ylabel("Avg Nodes Visited per Decision (Depth 4)")
    axes[0].set_title("Minimax vs. Alpha-Beta Visited Nodes (Depth = 4)")
    axes[0].grid(axis="y")
    axes[0].legend()

    colors = ["#38bdf8", "#a78bfa", "#34d399", "#fb7185"]
    for idx, sz in enumerate(sizes):
        sub = df[df["network_size"] == sz].sort_values("depth")
        axes[1].plot(
            sub["depth"], sub["pruning_pct_ordered"],
            marker="o", linewidth=2.3, color=colors[idx % len(colors)],
            label=f"Ordered AB ({sz} nodes)",
        )
        axes[1].plot(
            sub["depth"], sub["pruning_pct_unordered"],
            marker="s", linestyle="--", alpha=0.75, color=colors[idx % len(colors)],
            label=f"Unordered AB ({sz} nodes)",
        )
    axes[1].set_xticks(depths)
    axes[1].set_xlabel("Search Depth Limit (d)")
    axes[1].set_ylabel("Exact Nodes Pruned (%)")
    axes[1].set_ylim(0, 100)
    axes[1].set_title("Alpha-Beta Pruning Efficiency Across Depths & Sizes")
    axes[1].grid(True)
    axes[1].legend(fontsize=8, ncol=2)

    fig.suptitle("Minimax vs. Alpha-Beta Pruning — Dhaka OSM Road Network", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "pruning_comparison.png"))
    plt.close(fig)


def plot_scalability(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), dpi=180)
    sizes = sorted(df["network_size"].unique())
    alg_styles = {
        "minimax": ("Minimax (d=3)", "#f87171", "o"),
        "alphabeta": ("Alpha-Beta Ordered (d=3)", "#34d399", "s"),
        "mcts": ("Adversarial MCTS (100 iter)", "#38bdf8", "^"),
    }

    for alg, (label, color, marker) in alg_styles.items():
        sub = df[df["algorithm"] == alg].sort_values("network_size")
        axes[0].plot(sub["network_size"], sub["runtime_ms"], marker=marker, linewidth=2.4, color=color, label=label)
        axes[1].plot(sub["network_size"], sub["nodes_expanded"], marker=marker, linewidth=2.4, color=color, label=label)

    axes[0].set_xticks(sizes)
    axes[0].set_xlabel("Connected Dhaka Subgraph Size (Nodes)")
    axes[0].set_ylabel("Total Execution Time (ms)")
    axes[0].set_yscale("log")
    axes[0].set_title("Network Size vs. Execution Time (Log Scale)")
    axes[0].grid(True, which="both")
    axes[0].legend()

    axes[1].set_xticks(sizes)
    axes[1].set_xlabel("Connected Dhaka Subgraph Size (Nodes)")
    axes[1].set_ylabel("Expanded Nodes (Log Scale)")
    axes[1].set_yscale("log")
    axes[1].set_title("Network Size vs. Node Expansion (200–3000 Nodes)")
    axes[1].grid(True, which="both")
    axes[1].legend()

    fig.suptitle("Scalability Benchmark — Minimax vs. Alpha-Beta vs. MCTS", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "scalability_network_sizes.png"))
    plt.close(fig)


def plot_mcts_rollouts(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2), dpi=180)
    sizes = sorted(df["network_size"].unique())
    budgets = sorted(df["depth_or_rollouts"].unique())
    colors = {50: "#fbbf24", 100: "#38bdf8", 200: "#a78bfa", 500: "#34d399"}

    for b in budgets:
        sub = df[df["depth_or_rollouts"] == b].sort_values("network_size")
        axes[0].plot(sub["network_size"], sub["avg_mcts_reward"], marker="o", linewidth=2.2, color=colors[b], label=f"{b} Iter")
        axes[1].plot(sub["network_size"], sub["runtime_ms"], marker="s", linewidth=2.2, color=colors[b], label=f"{b} Iter")
        axes[2].plot(sub["network_size"], sub["layers_expanded"], marker="^", linewidth=2.2, color=colors[b], label=f"{b} Iter")

    for ax, title, ylabel in [
        (axes[0], "MCTS Iterations vs. Avg Reward", "Average Backpropagated Reward"),
        (axes[1], "MCTS Execution Time vs. Iterations", "Total Runtime (ms)"),
        (axes[2], "MCTS Search Depth & Expansion Layers", "Avg Max Tree Depth Expanded"),
    ]:
        ax.set_xticks(sizes)
        ax.set_xlabel("Subgraph Nodes")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True)
        ax.legend()

    fig.suptitle("MCTS Iteration Analysis (50, 100, 200, 500 Iterations)", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "mcts_rollouts_analysis.png"))
    plt.close(fig)


def plot_scenario_impact(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14, 9), dpi=180)
    scenarios = list(SCENARIOS)
    x = np.arange(len(scenarios))
    w = 0.34

    base = df[df["adversary_enabled"] == False].set_index("scenario").reindex(scenarios)
    adv = df[df["adversary_enabled"] == True].set_index("scenario").reindex(scenarios)

    axes[0, 0].bar(x - w / 2, base["route_distance_m"], width=w, label="No Disruption", color="#38bdf8")
    axes[0, 0].bar(x + w / 2, adv["route_distance_m"], width=w, label="Active Disruption Agent", color="#f87171")
    axes[0, 0].set_title("Route Distance (m): Baseline vs. Active Adversary")
    axes[0, 0].set_ylabel("Distance (meters)")

    axes[0, 1].bar(x - w / 2, base["avg_road_safety"], width=w, label="No Disruption", color="#34d399")
    axes[0, 1].bar(x + w / 2, adv["avg_road_safety"], width=w, label="Active Disruption Agent", color="#fb923c")
    axes[0, 1].set_title("Average Road Safety Score (0–100)")
    axes[0, 1].set_ylabel("Road Safety Index")
    axes[0, 1].set_ylim(0, 100)

    axes[1, 0].bar(x - w / 2, base["reroute_count"], width=w, label="No Disruption", color="#60a5fa")
    axes[1, 0].bar(x + w / 2, adv["reroute_count"], width=w, label="Active Disruption Agent", color="#f43f5e")
    axes[1, 0].set_title("Dynamic Re-routing Events Triggered")
    axes[1, 0].set_ylabel("Re-route Count")

    axes[1, 1].bar(x - w / 2, adv["perceived_cost"], width=w, label="Reported/Estimated Cost", color="#a78bfa")
    axes[1, 1].bar(x + w / 2, adv["true_cost"], width=w, label="Actual Realized Cost", color="#fbbf24")
    axes[1, 1].set_title("False Information Impact: Reported vs. Actual Cost")
    axes[1, 1].set_ylabel("Route Penalty Cost")

    for ax in axes.flat:
        ax.set_xticks(x)
        ax.set_xticklabels(scenarios)
        ax.grid(axis="y")
        ax.legend()

    fig.suptitle("Environmental Scenarios & Adversarial Disruption Impact (500-Node Dhaka Network)", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "scenario_adversarial_impact.png"))
    plt.close(fig)


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    t_start = time.perf_counter()

    print("[1/4] Benchmarking Minimax vs. Alpha-Beta Pruning (d=2,3,4; N=200..3000)...")
    df_pruning = benchmark_pruning()
    plot_pruning_comparison(df_pruning)
    df_pruning.to_csv(os.path.join(OUT_DIR, "pruning_benchmark.csv"), index=False)

    print("[2/4] Benchmarking Scalability across 200, 500, 1000, 3000 nodes...")
    df_scale = benchmark_scalability()
    plot_scalability(df_scale)

    print("[3/4] Benchmarking MCTS Iterations (50, 100, 200, 500)...")
    df_mcts = benchmark_mcts_rollouts()
    plot_mcts_rollouts(df_mcts)

    print("[4/4] Benchmarking Environmental Scenarios & False Information impact...")
    df_scen = benchmark_scenarios()
    plot_scenario_impact(df_scen)

    df_all = pd.concat([df_scale, df_mcts, df_scen], ignore_index=True)
    summary_csv = os.path.join(OUT_DIR, "benchmark_summary.csv")
    summary_json = os.path.join(OUT_DIR, "benchmark_summary.json")
    df_all.to_csv(summary_csv, index=False)
    with open(summary_json, "w", encoding="utf-8") as f:
        json.dump(
            {
                "pruning": df_pruning.to_dict(orient="records"),
                "episodes": df_all.to_dict(orient="records"),
            },
            f,
            indent=2,
        )

    elapsed = time.perf_counter() - t_start
    print(f"Done in {elapsed:.1f}s! Outputs written to {OUT_DIR}")


if __name__ == "__main__":
    main()
