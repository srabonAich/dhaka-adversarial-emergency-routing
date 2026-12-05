"""
Unified FastAPI ASGI Entrypoint (Lab 2 CSP + Lab 3 Adversarial Routing).
"""

import os
import sys

import uvicorn

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.main import app  # noqa: E402, F401
from src.api.lab3_router import (  # noqa: E402
    get_lab3_benchmarks,
    get_lab3_config,
    get_lab3_network,
    inspect_lab3_decision,
    simulate_lab3,
)

# Backwards-compatible aliases under /api/* in addition to /api/lab3/*
app.add_api_route("/api/config", get_lab3_config, methods=["GET"])
app.add_api_route("/api/network", get_lab3_network, methods=["GET"])
app.add_api_route("/api/simulate", simulate_lab3, methods=["POST"])
app.add_api_route("/api/inspect-decision", inspect_lab3_decision, methods=["POST"])
app.add_api_route("/api/benchmarks", get_lab3_benchmarks, methods=["GET"])

if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=False)
