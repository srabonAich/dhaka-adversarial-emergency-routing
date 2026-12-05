#!/usr/bin/env python3
"""
Dhaka Emergency AI Platform — Unified Launcher (Lab 2 CSP + Lab 3 Adversarial Routing)
Launches both FastAPI Backend (:8000) and Vite React Frontend (:5173) with a single command.

Usage:
    python3 run.py [--no-browser] [--backend-port 8000] [--frontend-port 5173]
"""

import argparse
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")

IS_WINDOWS = sys.platform.startswith("win")
if IS_WINDOWS:
    VENV_PYTHON = os.path.join(ROOT_DIR, ".venv", "Scripts", "python.exe")
    VENV_PIP = os.path.join(ROOT_DIR, ".venv", "Scripts", "pip.exe")
    NPM_CMD = "npm.cmd"
else:
    VENV_PYTHON = os.path.join(ROOT_DIR, ".venv", "bin", "python")
    VENV_PIP = os.path.join(ROOT_DIR, ".venv", "bin", "pip")
    NPM_CMD = "npm"

CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"

processes = []


def log(tag: str, msg: str, color: str = CYAN) -> None:
    timestamp = time.strftime("%H:%M:%S")
    print(f"{color}[{timestamp}] [{tag}]{RESET} {msg}")


def ensure_python_environment() -> None:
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


def ensure_frontend_environment() -> None:
    npm_path = shutil.which(NPM_CMD) or shutil.which("npm")
    if not npm_path:
        log("ERROR", "Node.js / npm is not installed or not in PATH.", RED)
        sys.exit(1)

    node_modules = os.path.join(FRONTEND_DIR, "node_modules")
    if not os.path.exists(node_modules):
        log("SETUP", "Installing frontend packages (npm install)...", YELLOW)
        subprocess.check_call([NPM_CMD, "install"], cwd=FRONTEND_DIR)
        log("SETUP", "Frontend dependencies installed.", GREEN)


def pipe_output(proc: subprocess.Popen, tag: str, color: str) -> None:
    try:
        if proc.stdout is None:
            return
        for line in iter(proc.stdout.readline, ""):
            if not line:
                break
            line_str = line.strip()
            if line_str and "\x1b[2J" not in line_str and "\x1bc" not in line_str:
                print(f"{color}[{tag}]{RESET} {line_str}")
    except Exception:
        pass


def wait_for_service(url: str, timeout: int = 45) -> bool:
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
    print()
    log("SYSTEM", "Shutting down Dhaka Emergency AI Platform...", YELLOW)
    for p in processes:
        if p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=3)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
    log("SYSTEM", "All servers stopped. Goodbye!", GREEN)
    sys.exit(0)


def main() -> None:
    parser = argparse.ArgumentParser(description="Dhaka Emergency AI Platform Launcher (Lab 2 + Lab 3)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    parser.add_argument("--backend-port", type=int, default=8000, help="Port for FastAPI backend (default: 8000)")
    parser.add_argument("--frontend-port", type=int, default=5173, help="Port for Vite frontend (default: 5173)")
    args = parser.parse_args()

    signal.signal(signal.SIGINT, clean_shutdown)
    signal.signal(signal.SIGTERM, clean_shutdown)

    print(f"\n{BOLD}{CYAN}========================================================================{RESET}")
    print(f"{BOLD}{CYAN}   DHAKA EMERGENCY AI PLATFORM — UNIFIED LAB 2 & LAB 3 LAUNCHER         {RESET}")
    print(f"{BOLD}{CYAN}   Lab 2: CSP Resource Allocation • Lab 3: Adversarial Emergency Routing{RESET}")
    print(f"{BOLD}{CYAN}========================================================================{RESET}\n")

    log("SYSTEM", "Checking Python & Node.js environment...")
    ensure_python_environment()
    ensure_frontend_environment()

    log("SYSTEM", f"Starting FastAPI backend on port {args.backend_port}...")
    backend_cmd = [
        VENV_PYTHON, "-m", "uvicorn",
        "backend.main:app",
        "--host", "0.0.0.0",
        "--port", str(args.backend_port),
    ]
    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=ROOT_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    processes.append(backend_proc)
    threading.Thread(target=pipe_output, args=(backend_proc, "BACKEND", GREEN), daemon=True).start()

    log("SYSTEM", f"Starting Vite frontend on port {args.frontend_port}...")
    frontend_cmd = [
        NPM_CMD, "run", "dev", "--",
        "--host", "0.0.0.0",
        "--port", str(args.frontend_port),
    ]
    frontend_proc = subprocess.Popen(
        frontend_cmd,
        cwd=FRONTEND_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    processes.append(frontend_proc)
    threading.Thread(target=pipe_output, args=(frontend_proc, "FRONTEND", CYAN), daemon=True).start()

    log("SYSTEM", "Loading Dhaka OSMnx network & waiting for services...")
    backend_ok = wait_for_service(f"http://127.0.0.1:{args.backend_port}/api/init", timeout=45)
    frontend_ok = wait_for_service(f"http://127.0.0.1:{args.frontend_port}/", timeout=20)
    if not backend_ok:
        log("WARN", f"Backend on port {args.backend_port} took longer than expected.", YELLOW)
    if not frontend_ok:
        log("WARN", f"Frontend on port {args.frontend_port} took longer than expected.", YELLOW)

    frontend_url = f"http://localhost:{args.frontend_port}"
    api_url = f"http://localhost:{args.backend_port}"
    docs_url = f"http://localhost:{args.backend_port}/docs"

    print(f"\n{BOLD}{GREEN}✓ Lab 2 + Lab 3 Unified Platform is running!{RESET}")
    print(f"  • {BOLD}Unified Dashboard:{RESET} {CYAN}{frontend_url}{RESET} (also served at {api_url})")
    print(f"  • {BOLD}Backend API:{RESET}       {CYAN}{api_url}{RESET}")
    print(f"  • {BOLD}Swagger Docs:{RESET}      {CYAN}{docs_url}{RESET}\n")
    print(f"{YELLOW}Press Ctrl+C at any time to stop all servers.{RESET}\n")

    if not args.no_browser:
        try:
            webbrowser.open(frontend_url)
        except Exception:
            pass

    try:
        while True:
            for p in processes:
                if p.poll() is not None:
                    log("SYSTEM", f"Process exited with code {p.returncode}. Shutting down.", RED)
                    clean_shutdown()
            time.sleep(0.5)
    except KeyboardInterrupt:
        clean_shutdown()


if __name__ == "__main__":
    main()
