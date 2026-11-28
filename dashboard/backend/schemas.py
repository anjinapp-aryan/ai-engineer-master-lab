"""Pydantic schemas for the local dashboard backend API."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class LessonSummary(BaseModel):
    """Structured metadata parsed from a curriculum or custom-track lesson."""

    slug: str
    title: str
    phase_slug: str
    source: Literal["phases", "custom-tracks"]
    lesson_type: str | None = None
    languages: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    estimated_minutes: int | None = None
    time_label: str | None = None
    hook: str | None = None
    doc_path: str
    has_code: bool = False
    has_quiz: bool = False
    has_outputs: bool = False


class PhaseSummary(BaseModel):
    """Phase or custom track grouping containing ordered lessons."""

    slug: str
    phase_number: int | None = None
    title: str
    source: Literal["phases", "custom-tracks"]
    lesson_count: int
    total_estimated_minutes: int = 0
    lessons: list[LessonSummary] = Field(default_factory=list)


class CurriculumResponse(BaseModel):
    """Response payload for GET /api/v1/curriculum."""

    generated_at: str
    total_phases: int
    total_lessons: int
    total_estimated_minutes: int
    sources: list[str]
    phases: list[PhaseSummary]


class AuditResult(BaseModel):
    """Execution result for a single repository audit script."""

    name: str
    command: str
    status: str
    exit_code: int
    duration_ms: int
    summary: str
    error_trace: str | None = None


class StageResult(BaseModel):
    """Execution result for one project stage."""

    id: str
    number: int
    language: str
    status: str
    tests: int = 0
    skipped_tests: int = 0
    duration_ms: int = 0
    error_trace: str | None = None


class ProjectResult(BaseModel):
    """Aggregated grading result for one repository project."""

    id: str
    title: str
    mode: str = "solution"
    status: str
    duration_ms: int = 0
    all_stages_passed: bool = False
    stages: list[StageResult] = Field(default_factory=list)
    error_trace: str | None = None


class TelemetryRunSummary(BaseModel):
    """Compact summary entry from learning-artifacts/runs/index.json."""

    run_id: str
    file: str
    timestamp_utc: str
    git_commit: str | None = None
    mode: str
    suite: str
    overall_status: str
    pass_rate: float
    total_duration_ms: int
    stages_passed: int
    stages_total: int


class TelemetryRunDetail(BaseModel):
    """Full telemetry report loaded from learning-artifacts/runs/run_*.json."""

    schema_version: str = "1.0"
    run_id: str
    timestamp_utc: str
    git: dict[str, Any] = Field(default_factory=dict)
    environment: dict[str, Any] = Field(default_factory=dict)
    config: dict[str, Any] = Field(default_factory=dict)
    audits: list[AuditResult] = Field(default_factory=list)
    projects: list[ProjectResult] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    llm_telemetry: dict[str, Any] = Field(default_factory=dict)


class TelemetryRunsResponse(BaseModel):
    """Response payload for GET /api/v1/telemetry/runs."""

    runs_dir: str
    total_runs: int
    runs: list[TelemetryRunSummary] = Field(default_factory=list)
    latest_run: TelemetryRunDetail | None = None


class ChecklistItem(BaseModel):
    """Markdown checklist entry parsed from LEARNING.md."""

    text: str
    completed: bool
    section: str | None = None


class LearningPathEntry(BaseModel):
    """Row from the ## Path table in LEARNING.md."""

    phase: str
    name: str
    status: str
    estimated_hours: str | None = None


class ProgressLogEntry(BaseModel):
    """Row from the ## Progress log table in LEARNING.md."""

    date: str
    lesson: str
    quiz: str
    note: str


class RoadmapPhaseProgress(BaseModel):
    """Phase completion rollup parsed from ROADMAP.md."""

    phase: str
    title: str
    status: str
    lessons_total: int
    lessons_complete: int
    lessons_in_progress: int
    lessons_planned: int


class ProjectTelemetryCrossRef(BaseModel):
    """Cross-reference between a project and its latest telemetry stage completion."""

    project_id: str
    title: str
    latest_status: str
    stages_passed: int
    stages_total: int
    completion_pct: float


class ProgressResponse(BaseModel):
    """Response payload for GET /api/v1/progress."""

    learning_file_present: bool
    learning_file_path: str
    mission: str | None = None
    placement: dict[str, str] = Field(default_factory=dict)
    checklists: list[ChecklistItem] = Field(default_factory=list)
    checklist_completed: int = 0
    checklist_total: int = 0
    learning_path: list[LearningPathEntry] = Field(default_factory=list)
    progress_log: list[ProgressLogEntry] = Field(default_factory=list)
    roadmap_phases: list[RoadmapPhaseProgress] = Field(default_factory=list)
    roadmap_summary: dict[str, int] = Field(default_factory=dict)
    latest_run_id: str | None = None
    project_stage_completions: list[ProjectTelemetryCrossRef] = Field(default_factory=list)


class RunnerExecuteRequest(BaseModel):
    """Request payload for POST /api/v1/runner/execute."""

    target: Literal["test", "test-strict", "benchmark", "sync"] = "test"
    suite: Literal["smoke", "baseline", "all"] = "baseline"
    dry_run: bool = False


class RunnerJobStatus(BaseModel):
    """Execution status and buffered logs for a background runner job."""

    job_id: str
    target: str
    suite: str
    dry_run: bool
    command: list[str]
    status: Literal["queued", "running", "completed", "failed"]
    started_at: str
    finished_at: str | None = None
    duration_ms: int | None = None
    exit_code: int | None = None
    logs: list[str] = Field(default_factory=list)


class RunnerExecuteResponse(BaseModel):
    """Response payload for POST /api/v1/runner/execute."""

    job_id: str
    status: str
    status_url: str
    command: list[str]
