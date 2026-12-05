# CSE 4101 — Dhaka Emergency AI Platform (Lab 2 + Lab 3 Unified)

Unified emergency response & routing platform combining **Lab 2 (CSP Resource Allocation)** and **Lab 3 (Adversarial Emergency Vehicle Routing)** on the **exact same Dhaka OpenStreetMap drive network** (`24,314` nodes, `60,251` edges, and `30` real Dhaka resource centers).

## Architecture

- **`backend/`** — Complete Lab 2 FastAPI server (`main.py`, `graph_loader.py`, `dhaka_landmarks.py`, `csp_formulation.py`, `csp_solver.py`, `models.py`, `scale_generator.py`, `dhaka_emergency_network.graphml`) with Lab 3 router mounted under `/api/lab3/*`.
- **`src/network/dhaka_network.py`** — Reuses `backend/dhaka_emergency_network.graphml` and deterministically extracts strongly connected subgraphs of **200, 500, 1000, and 3000 nodes** enriched with Distance, Traffic Congestion, Waterlogging, Road Damage/Block, and Road Safety.
- **`src/game/`** — Sequential two-player game (`state.py`, `utility.py`, `engine.py`) with separate `true_state` & `perceived_state`, configurable `ObjectiveWeights (w1..w5)` (`Utility = -Cost`), `DisruptionConfig` (all 5 disruption scenarios + Random/Mixed), and alternative route extraction.
- **`src/algorithms/`** — Depth-limited `minimax.py`, `alphabeta.py` (move ordering + exact Minimax verification), and two-player adversarial `mcts.py` (`50, 100, 200, 500` iterations).
- **`frontend/`** — Unified React + TypeScript + Tailwind + Leaflet OSM (`.dark-tiles`) application supporting both **Lab 2 (CSP Emergency Allocation + BT/CBJ Tree Simulator)** and **Lab 3 (Live Adversarial Map, Algorithm Comparison, and Precomputed Benchmarks)**.
- **`scripts/run_benchmarks.py`** — Offline benchmark runner generating real experimental CSV/JSON data and PNG charts in `outputs/benchmarks/`.
- **`tests/test_algorithms.py`** — Automated pytest verification suite for both Lab 2 and Lab 3.

## Exact Commands

### 1. Launch the Unified Lab 2 + Lab 3 Application
```bash
python3 run.py
```
- **Unified Dashboard (Vite + React):** `http://localhost:5173` (also served at `http://localhost:8000`)
- **Backend API & Swagger Docs:** `http://localhost:8000/docs`

### 2. Re-run Offline Benchmarks (200–3000 Nodes, 50–500 MCTS Iterations)
```bash
.venv/bin/python scripts/run_benchmarks.py
```

### 3. Run Automated Verification Tests
```bash
.venv/bin/pytest -v tests/test_algorithms.py
```
