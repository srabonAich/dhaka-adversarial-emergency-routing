#!/usr/bin/env python3
"""
CSE 4101 — AI Lab 3: Adversarial Emergency Vehicle Routing in Dhaka
Single-command System Launcher.

Running `python3 run.py` sets up/verifies `.venv`, ensures dependencies are installed,
starts the FastAPI + Leaflet interactive dashboard (`app:app`), waits until the
24,314-node Dhaka road network is loaded, and opens the dashboard in your browser.

Usage:
    python3 run.py [--no-browser] [--port 8000]
"""

import argparse
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))

IS_WINDOWS = sys.platform.startswith("win")
if IS_WINDOWS:
    VENV_PYTHON = os.path.join(ROOT_DIR, ".venv", "Scripts", "python.exe")
    VENV_PIP = os.path.join(ROOT_DIR, ".venv", "Scripts", "pip.exe")
else:
    VENV_PYTHON = os.path.join(ROOT_DIR, ".venv", "bin", "python")
    VENV_PIP = os.path.join(ROOT_DIR, ".venv", "bin", "pip")

CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"

server_proc = None


def log(tag: str, msg: str, color: str = CYAN) -> None:
    timestamp = time.strftime("%H:%M:%S")
    print(f"{color}[{timestamp}] [{tag}]{RESET} {msg}")


def ensure_python_environment() -> None:
    """Ensures `.venv` exists and all packages from requirements.txt are installed."""
    if not os.path.exists(VENV_PYTHON):
        log("SETUP", f"Virtualenv not found at {VENV_PYTHON}. Creating .venv...", YELLOW)
        subprocess.check_call([sys.executable, "-m", "venv", os.path.join(ROOT_DIR, ".venv")])
        log("SETUP", "Virtualenv created successfully.", GREEN)

    req_file = os.path.join(ROOT_DIR, "requirements.txt")
    if os.path.exists(req_file):
        test_code = "import fastapi, uvicorn, networkx, osmnx, matplotlib, pydantic; print('ok')"
        res = subprocess.run([VENV_PYTHON, "-c", test_code], capture_output=True, text=True)
        if res.returncode != 0:
            log("SETUP", "Installing Python dependencies from requirements.txt...", YELLOW)
            subprocess.check_call([VENV_PIP, "install", "-r", req_file])
            log("SETUP", "Dependencies installed.", GREEN)


def pipe_output(proc: subprocess.Popen, tag: str, color: str) -> None:
    try:
        if proc.stdout is None:
            return
        for line in iter(proc.stdout.readline, ""):
            if not line:
                break
            line_str = line.strip()
            if line_str:
                print(f"{color}[{tag}]{RESET} {line_str}")
    except Exception:
        pass


def wait_for_service(url: str, timeout: int = 45) -> bool:
    """Polls URL without proxy interference until HTTP 200 or timeout expires."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DhakaLab3Launcher"})
            with opener.open(req, timeout=2.0) as resp:
                if resp.status in (200, 304):
                    return True
        except Exception:
            pass
        time.sleep(0.4)
    return False


def clean_shutdown(signum=None, frame=None) -> None:
    global server_proc
    print()
    log("SYSTEM", "Shutting down Adversarial Emergency Routing server...", YELLOW)
    if server_proc is not None and server_proc.poll() is None:
        try:
            server_proc.terminate()
            server_proc.wait(timeout=3)
        except Exception:
            try:
                server_proc.kill()
            except Exception:
                pass
    log("SYSTEM", "Server stopped. Goodbye!", GREEN)
    sys.exit(0)


def main() -> None:
    global server_proc
    parser = argparse.ArgumentParser(description="CSE 4101 AI Lab 3 — Launcher")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    parser.add_argument("--port", type=int, default=8000, help="Port for FastAPI dashboard (default: 8000)")
    args = parser.parse_args()

    signal.signal(signal.SIGINT, clean_shutdown)
    signal.signal(signal.SIGTERM, clean_shutdown)

    print(f"\n{BOLD}{CYAN}========================================================================{RESET}")
    print(f"{BOLD}{CYAN}   CSE 4101 — AI LAB 3: ADVERSARIAL EMERGENCY ROUTING IN DHAKA         {RESET}")
    print(f"{BOLD}{CYAN}   Minimax • Alpha-Beta Pruning • Adversarial MCTS • Lab 2 OSM Network  {RESET}")
    print(f"{BOLD}{CYAN}========================================================================{RESET}\n")

    log("SYSTEM", "Verifying Python environment...")
    ensure_python_environment()

    log("SYSTEM", f"Starting FastAPI + Leaflet Dashboard on port {args.port}...")
    cmd = [
        VENV_PYTHON,
        "-m",
        "uvicorn",
        "app:app",
        "--host",
        "0.0.0.0",
        "--port",
        str(args.port),
    ]
    server_proc = subprocess.Popen(
        cmd,
        cwd=ROOT_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    t_out = threading.Thread(target=pipe_output, args=(server_proc, "SERVER", GREEN), daemon=True)
    t_out.start()

    log("SYSTEM", "Loading Dhaka OSMnx network & waiting for server readiness...")
    ready = wait_for_service(f"http://127.0.0.1:{args.port}/api/config", timeout=45)
    if not ready:
        log("WARN", f"Server on port {args.port} took longer than expected to respond.", YELLOW)

    app_url = f"http://localhost:{args.port}"
    docs_url = f"http://localhost:{args.port}/docs"

    print(f"\n{BOLD}{GREEN}✓ AI Lab 3 Dashboard is running!{RESET}")
    print(f"  • {BOLD}Interactive Dashboard:{RESET} {CYAN}{app_url}{RESET}")
    print(f"  • {BOLD}API Documentation:{RESET}     {CYAN}{docs_url}{RESET}\n")
    print(f"{YELLOW}Press Ctrl+C at any time to stop the server.{RESET}\n")

    if not args.no_browser:
        try:
            webbrowser.open(app_url)
        except Exception:
            pass

    try:
        while True:
            if server_proc.poll() is not None:
                log("SYSTEM", f"Server exited with code {server_proc.returncode}.", RED)
                clean_shutdown()
            time.sleep(0.5)
    except KeyboardInterrupt:
        clean_shutdown()


if __name__ == "__main__":
    main()
