export interface HealthResponse {
  status: string;
  repo_root: string;
  git_commit: string | null;
  git_branch: string | null;
  git_dirty: boolean;
}

export interface LessonSummary {
  slug: string;
  title: string;
  phase_slug: string;
  source: 'phases' | 'custom-tracks';
  lesson_type: string | null;
  languages: string[];
  prerequisites: string[];
  estimated_minutes: number | null;
  time_label: string | null;
  hook: string | null;
  doc_path: string;
  has_code: boolean;
  has_quiz: boolean;
  has_outputs: boolean;
}

export interface PhaseSummary {
  slug: string;
  phase_number: number | null;
  title: string;
  source: 'phases' | 'custom-tracks';
  lesson_count: number;
  total_estimated_minutes: number;
  lessons: LessonSummary[];
}

export interface CurriculumResponse {
  generated_at: string;
  total_phases: number;
  total_lessons: number;
  total_estimated_minutes: number;
  sources: string[];
  phases: PhaseSummary[];
}

export interface AuditResult {
  name: string;
  command: string;
  status: string;
  exit_code: number;
  duration_ms: number;
  summary: string;
  error_trace: string | null;
}

export interface StageResult {
  id: string;
  number: number;
  language: string;
  status: string;
  tests: number;
  skipped_tests: number;
  duration_ms: number;
  error_trace: string | null;
}

export interface ProjectResult {
  id: string;
  title: string;
  mode: string;
  status: string;
  duration_ms: number;
  all_stages_passed: boolean;
  stages: StageResult[];
  error_trace: string | null;
}

export interface TelemetryRunSummary {
  run_id: string;
  file: string;
  timestamp_utc: string;
  git_commit: string | null;
  mode: string;
  suite: string;
  overall_status: string;
  pass_rate: number;
  total_duration_ms: number;
  stages_passed: number;
  stages_total: number;
}

export interface TelemetryRunDetail {
  schema_version: string;
  run_id: string;
  timestamp_utc: string;
  git: Record<string, unknown>;
  environment: Record<string, unknown>;
  config: Record<string, unknown>;
  audits: AuditResult[];
  projects: ProjectResult[];
  summary: {
    overall_status?: string;
    total_duration_ms?: number;
    audits_total?: number;
    audits_passed?: number;
    audits_failed?: number;
    projects_total?: number;
    projects_passed?: number;
    projects_failed?: number;
    stages_total?: number;
    stages_passed?: number;
    stages_failed?: number;
    stages_skipped?: number;
    tests_total?: number;
    pass_rate?: number;
  };
  llm_telemetry: Record<string, unknown>;
}

export interface TelemetryRunsResponse {
  runs_dir: string;
  total_runs: number;
  runs: TelemetryRunSummary[];
  latest_run: TelemetryRunDetail | null;
}

export interface ChecklistItem {
  text: string;
  completed: boolean;
  section: string | null;
}

export interface LearningPathEntry {
  phase: string;
  name: string;
  status: string;
  estimated_hours: string | null;
}

export interface ProgressLogEntry {
  date: string;
  lesson: string;
  quiz: string;
  note: string;
}

export interface RoadmapPhaseProgress {
  phase: string;
  title: string;
  status: string;
  lessons_total: number;
  lessons_complete: number;
  lessons_in_progress: number;
  lessons_planned: number;
}

export interface ProjectTelemetryCrossRef {
  project_id: string;
  title: string;
  latest_status: string;
  stages_passed: number;
  stages_total: number;
  completion_pct: number;
}

export interface ProgressResponse {
  learning_file_present: boolean;
  learning_file_path: string;
  mission: string | null;
  placement: Record<string, string>;
  checklists: ChecklistItem[];
  checklist_completed: number;
  checklist_total: number;
  learning_path: LearningPathEntry[];
  progress_log: ProgressLogEntry[];
  roadmap_phases: RoadmapPhaseProgress[];
  roadmap_summary: {
    total: number;
    complete: number;
    in_progress: number;
    planned: number;
  };
  latest_run_id: string | null;
  project_stage_completions: ProjectTelemetryCrossRef[];
}

export type RunnerTarget = 'test' | 'test-strict' | 'benchmark' | 'sync';
export type RunnerSuite = 'smoke' | 'baseline' | 'all';

export interface RunnerExecuteRequest {
  target: RunnerTarget;
  suite: RunnerSuite;
  dry_run: boolean;
}

export interface RunnerExecuteResponse {
  job_id: string;
  status: string;
  status_url: string;
  command: string[];
}

export interface RunnerJobStatus {
  job_id: string;
  target: string;
  suite: string;
  dry_run: boolean;
  command: string[];
  status: 'queued' | 'running' | 'completed' | 'failed';
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  exit_code: number | null;
  logs: string[];
}
