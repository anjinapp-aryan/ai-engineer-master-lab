"""FastAPI entry point for the local-first AI Engineer Master Lab dashboard."""

from __future__ import annotations

import subprocess
from typing import Any, Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from dashboard.backend.indexer import (
    REPO_ROOT,
    compare_telemetry_runs,
    load_progress,
    load_telemetry_runs,
    scan_curriculum,
)
from dashboard.backend.runner import RunnerManager
from dashboard.backend.schemas import (
    CurriculumResponse,
    ProgressResponse,
    RunCompareResponse,
    RunnerExecuteRequest,
    RunnerExecuteResponse,
    RunnerJobStatus,
    TelemetryRunsResponse,
)

app = FastAPI(
    title="AI Engineer Master Lab Dashboard API",
    version="1.0.0",
    description="Local-first curriculum indexer, progress tracker, and telemetry runner service.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

runner_manager = RunnerManager(repo_root=REPO_ROOT)


def _git_health_info() -> dict[str, Any]:
    def _git(*args: str) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""

    commit = _git("rev-parse", "--short", "HEAD")
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    dirty = bool(_git("status", "--porcelain"))
    return {
        "git_commit": commit or None,
        "git_branch": branch or None,
        "git_dirty": dirty,
    }


@app.get("/health")
def health() -> dict[str, Any]:
    """Service liveness endpoint with repository git metadata."""
    return {"status": "ok", "repo_root": str(REPO_ROOT), **_git_health_info()}


@app.get("/api/v1/curriculum", response_model=CurriculumResponse)
def get_curriculum(
    source: Literal["all", "phases", "custom-tracks"] = Query(default="all"),
) -> CurriculumResponse:
    """Scan `phases/` and `custom-tracks/` and return structured curriculum metadata."""
    return scan_curriculum(repo_root=REPO_ROOT, source=source)


@app.get("/api/v1/telemetry/runs", response_model=TelemetryRunsResponse)
def get_telemetry_runs(
    limit: int = Query(default=20, ge=1, le=200),
    include_latest_detail: bool = Query(default=True),
) -> TelemetryRunsResponse:
    """Return indexed telemetry runs and the latest run's stage breakdown."""
    return load_telemetry_runs(
        repo_root=REPO_ROOT,
        limit=limit,
        include_latest_detail=include_latest_detail,
    )


@app.get("/api/v1/telemetry/runs/compare", response_model=RunCompareResponse)
def get_telemetry_runs_compare(
    base: str | None = Query(default=None),
    target: str | None = Query(default=None),
) -> RunCompareResponse:
    """Compare two telemetry runs (defaults to latest vs previous) and return metric deltas."""
    try:
        return compare_telemetry_runs(
            repo_root=REPO_ROOT,
            base_run_id=base,
            target_run_id=target,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/v1/progress", response_model=ProgressResponse)
def get_progress() -> ProgressResponse:
    """Parse LEARNING.md + ROADMAP.md and cross-reference latest project stages."""
    return load_progress(repo_root=REPO_ROOT)


@app.post("/api/v1/runner/execute", response_model=RunnerExecuteResponse, status_code=202)
def execute_runner(request: RunnerExecuteRequest) -> RunnerExecuteResponse:
    """Trigger `make test`, `make test-strict`, or `make benchmark` in the background."""
    job = runner_manager.start(request)
    return RunnerExecuteResponse(
        job_id=job.job_id,
        status=job.status,
        status_url=f"/api/v1/runner/jobs/{job.job_id}",
        command=job.command,
    )


@app.get("/api/v1/runner/jobs/{job_id}", response_model=RunnerJobStatus)
def get_runner_job(job_id: str) -> RunnerJobStatus:
    """Fetch execution status and captured stdout/stderr logs for a runner job."""
    job = runner_manager.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return job


@app.get("/api/v1/runner/jobs/{job_id}/stream")
async def stream_runner_job(job_id: str) -> StreamingResponse:
    """Stream stdout/stderr output for a background runner job via SSE."""
    if runner_manager.get(job_id) is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return StreamingResponse(runner_manager.stream_logs(job_id), media_type="text/event-stream")
