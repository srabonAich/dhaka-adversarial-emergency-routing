# CSE 4101 — AI Lab 3: Adversarial Emergency Vehicle Routing in Dhaka

Two-agent sequential adversarial search system built directly on the **exact Lab 2 Dhaka OpenStreetMap (OSM) drive network** (`24,314` nodes, `60,251` edges) and real Dhaka emergency resource centers (`backend/dhaka_emergency_network.graphml`, `backend/graph_loader.py`, `backend/dhaka_landmarks.py`).

## Project Structure

- `src/network/dhaka_network.py` — Reuses the Lab 2 Dhaka OSMnx graph and deterministically extracts strongly connected subgraphs of **200, 500, 1000, and 3000 nodes** enriched with all 5 road metrics (`length_m`, `congestion`, `waterlogging`, `damage` + `blocked`, and `safety`).
- `src/game/state.py` — Copy-on-write `GameState` (`true_state` & `perceived_state`), Coordinator `MAX` actions, and all 5 Disruption Agent `MIN` actions (`CONGESTION_SPIKE`, `WATERLOGGING_SURGE`, `ROAD_BLOCK`, `FALSE_INFO`, `NO_DISRUPTION`).
- `src/game/utility.py` — Multi-metric `evaluate_state` (`EVAL(s)`) and road-topology shortest-cost heuristics incorporating road distance, congestion, waterlogging, damage, and road safety.
- `src/game/engine.py` — Sequential two-player simulation engine with dynamic re-routing, alternate hospital switching, and turn-by-turn event logging.
- `src/algorithms/` — Depth-limited `minimax.py`, `alphabeta.py` (with move ordering & exact Minimax verification), and two-player adversarial `mcts.py` (UCB1 selection, expansion, rollout policy, backpropagation).
- `scripts/run_benchmarks.py` — Offline benchmark runner generating high-resolution PNG charts and CSV/JSON summaries in `outputs/benchmarks/`.
- `app.py` & `static/index.html` — FastAPI server and 3-tab interactive Leaflet dashboard.
- `tests/test_algorithms.py` — Automated pytest suite.

## Setup & Exact Commands

All dependencies are installed in `.venv/`.

### 1. Launch Interactive Web Dashboard
```bash
python3 run.py
```
*(Or `.venv/bin/python app.py`)* — then open `http://localhost:8000` in your browser.
- **Tab 1 — Live Adversarial Simulation:** Interactive Dhaka map, start/hospital selection, environmental scenarios, algorithm selector, KPI cards, and turn-by-turn Adversarial Event Log.
- **Tab 2 — Algorithm & Tree Inspector:** Side-by-side comparison proving Alpha-Beta matches Minimax's exact value while pruning nodes, plus MCTS UCB1 & root child visit table.
- **Tab 3 — Benchmark Gallery:** Pre-generated PNG charts & CSV summary covering 200–3000 nodes, 50/100/200 rollouts, and all 3 weather/traffic scenarios.

### 2. Re-run Offline Benchmarks & Generate Charts
```bash
.venv/bin/python scripts/run_benchmarks.py
```
Outputs are written to `outputs/benchmarks/`.

### 3. Run Automated Verification Tests
```bash
.venv/bin/pytest -v tests/test_algorithms.py
```
