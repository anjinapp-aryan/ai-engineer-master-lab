#!/usr/bin/env python3
"""Run the FastAPI dashboard backend and Vite frontend concurrently."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time


REPO_ROOT = Path(__file__).resolve().parent.parent


def _resolve_npm() -> str:
    npm_cmd = shutil.which("npm.cmd" if os.name == "nt" else "npm") or shutil.which("npm")
    if not npm_cmd:
        raise FileNotFoundError("npm executable not found on PATH")
    return npm_cmd


def main() -> int:
    backend_cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "dashboard.backend.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ]
    frontend_cmd = [_resolve_npm(), "--prefix", "dashboard/frontend", "run", "dev"]

    backend = subprocess.Popen(backend_cmd, cwd=REPO_ROOT)
    frontend = subprocess.Popen(frontend_cmd, cwd=REPO_ROOT)
    procs = [backend, frontend]

    def _shutdown(*_args: object) -> None:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()

    signal.signal(signal.SIGINT, _shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _shutdown)

    try:
        while all(proc.poll() is None for proc in procs):
            time.sleep(0.5)
        for proc in procs:
            if proc.poll() is not None and proc.returncode != 0:
                _shutdown()
                return proc.returncode
        return 0
    except KeyboardInterrupt:
        _shutdown()
        return 0
    finally:
        for proc in procs:
            if proc.poll() is None:
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
