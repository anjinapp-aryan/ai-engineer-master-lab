"""Asynchronous subprocess runner for Makefile / telemetry test targets."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import uuid

from dashboard.backend.schemas import RunnerExecuteRequest, RunnerJobStatus

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MAX_LOG_LINES = 2000


def _find_make_executable() -> str | None:
    """Resolve `make` on PATH or in the standard WinGet installation directory."""
    found = shutil.which("make")
    if found:
        return found
    if os.name == "nt":
        winget_pkg_root = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
        if winget_pkg_root.is_dir():
            for candidate in winget_pkg_root.glob("ezwinports.make*/bin/make.exe"):
                if candidate.is_file():
                    return str(candidate)
    return None


def build_runner_command(req: RunnerExecuteRequest) -> list[str]:
    """Build the command argv for the requested make target or Python/Bash fallback."""
    make_exe = _find_make_executable()
    if make_exe:
        cmd = [make_exe]
        if req.dry_run:
            cmd.append("-n")
        cmd.append(req.target)
        if req.target != "sync":
            cmd.append(f"SUITE={req.suite}")
        return cmd

    if req.target == "sync":
        bash_exe = "C:/Program Files/Git/bin/bash.exe" if os.name == "nt" else "bash"
        cmd = [bash_exe, "./scripts/sync_upstream.sh"]
        if req.dry_run:
            cmd.append("--dry-run")
        return cmd

    mode_map = {"test": "test", "test-strict": "strict", "benchmark": "benchmark"}
    cmd = [sys.executable, "scripts/run_telemetry.py", "--mode", mode_map[req.target], "--suite", req.suite]
    if req.target == "test-strict":
        cmd.append("--strict")
    if req.dry_run:
        cmd.append("--help")
    return cmd


class RunnerManager:
    """Manages non-blocking background runner jobs and buffered log streaming."""

    def __init__(self, repo_root: Path = REPO_ROOT) -> None:
        self._repo_root = repo_root
        self._lock = threading.Lock()
        self._jobs: dict[str, RunnerJobStatus] = {}

    def start(self, req: RunnerExecuteRequest) -> RunnerJobStatus:
        """Spawn a background thread to execute the requested test/benchmark target."""
        job_id = uuid.uuid4().hex[:12]
        command = build_runner_command(req)
        job = RunnerJobStatus(
            job_id=job_id,
            target=req.target,
            suite=req.suite,
            dry_run=req.dry_run,
            command=command,
            status="queued",
            started_at=datetime.now(timezone.utc).isoformat(),
        )
        with self._lock:
            self._jobs[job_id] = job

        thread = threading.Thread(target=self._run_job, args=(job_id, command), daemon=True)
        thread.start()
        return job

    def get(self, job_id: str) -> RunnerJobStatus | None:
        """Return a snapshot of a job's status and captured output lines."""
        with self._lock:
            job = self._jobs.get(job_id)
            return job.model_copy(deep=True) if job else None

    def _append_log(self, job_id: str, line: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.logs.append(line.rstrip("\r\n"))
            if len(job.logs) > MAX_LOG_LINES:
                del job.logs[: len(job.logs) - MAX_LOG_LINES]

    def _run_job(self, job_id: str, command: list[str]) -> None:
        started = time.monotonic()
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].status = "running"

        env = dict(os.environ, PYTHONUNBUFFERED="1")
        if os.name == "nt":
            make_exe = _find_make_executable()
            if make_exe:
                make_dir = str(Path(make_exe).parent)
                if make_dir not in env.get("PATH", ""):
                    env["PATH"] = f"{make_dir}{os.pathsep}{env.get('PATH', '')}"

        exit_code = 1
        try:
            proc = subprocess.Popen(
                command,
                cwd=self._repo_root,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert proc.stdout is not None
            try:
                for line in proc.stdout:
                    self._append_log(job_id, line)
            finally:
                proc.stdout.close()
            exit_code = proc.wait()
        except Exception as exc:  # pragma: no cover - defensive guard
            self._append_log(job_id, f"runner error: {exc}")
            exit_code = 1

        duration_ms = round((time.monotonic() - started) * 1000)
        finished_at = datetime.now(timezone.utc).isoformat()
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.exit_code = exit_code
                job.duration_ms = duration_ms
                job.finished_at = finished_at
                job.status = "completed" if exit_code == 0 else "failed"

    async def stream_logs(self, job_id: str):
        """Yield Server-Sent Events lines as the background job produces output."""
        cursor = 0
        while True:
            job = self.get(job_id)
            if job is None:
                yield "event: error\ndata: job not found\n\n"
                return
            while cursor < len(job.logs):
                line = job.logs[cursor]
                cursor += 1
                yield f"data: {line}\n\n"
            if job.status in ("completed", "failed"):
                yield f"event: done\ndata: {job.status} (exit_code={job.exit_code})\n\n"
                return
            await asyncio.sleep(0.2)
