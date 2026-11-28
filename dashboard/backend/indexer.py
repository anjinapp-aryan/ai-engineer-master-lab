"""Filesystem indexer for curriculum Markdown, LEARNING.md, ROADMAP.md, and telemetry runs."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any, Literal

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover - stdlib fallback
    yaml = None

from dashboard.backend.schemas import (
    ChecklistItem,
    CurriculumResponse,
    LearningPathEntry,
    LessonSummary,
    PhaseSummary,
    ProgressLogEntry,
    ProgressResponse,
    ProjectDelta,
    ProjectTelemetryCrossRef,
    RoadmapPhaseProgress,
    RunCompareResponse,
    TelemetryRunDetail,
    TelemetryRunSummary,
    TelemetryRunsResponse,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

PHASE_DIR_RE = re.compile(r"^(\d{2})-([a-z0-9-]+)$")
BOLD_META_RE = re.compile(r"^\*\*([A-Za-z][A-Za-z0-9 _-]*):\*\*\s*(.+)$")
H1_RE = re.compile(r"^#\s+(.+)$")
HOOK_RE = re.compile(r"^>\s+(.+)$")
CHECKLIST_RE = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+(.+)$")
ROADMAP_PHASE_RE = re.compile(r"^##\s+Phase\s+(\d+):\s+(.+?)\s+—\s+(✅|🚧|⬚)")
ROADMAP_ROW_RE = re.compile(r"^\|\s*\d+\s*\|\s*(.+?)\s*\|\s*(✅|🚧|⬚)\s*\|")
MINUTES_RE = re.compile(r"(\d+)\s*(?:min|minute|minutes)\b", re.IGNORECASE)
HOURS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hour|hours)\b", re.IGNORECASE)

STATUS_MAP = {"✅": "complete", "🚧": "in-progress", "⬚": "planned"}


def _humanize_slug(slug: str) -> str:
    cleaned = re.sub(r"^\d{2}-", "", slug)
    return " ".join(word.capitalize() for word in cleaned.split("-") if word)


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Split optional YAML frontmatter from Markdown body using PyYAML or stdlib fallback."""
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, text

    raw_fm = "\n".join(lines[1:end_idx])
    body = "\n".join(lines[end_idx + 1 :])
    if yaml is not None:
        try:
            loaded = yaml.safe_load(raw_fm)
            if isinstance(loaded, dict):
                return loaded, body
        except yaml.YAMLError:
            pass

    parsed: dict[str, Any] = {}
    for line in raw_fm.splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, val = line.split(":", 1)
        parsed[key.strip()] = val.strip().strip("\"'")
    return parsed, body


def _parse_estimated_minutes(time_label: str | None) -> int | None:
    if not time_label:
        return None
    min_match = MINUTES_RE.search(time_label)
    if min_match:
        return int(min_match.group(1))
    hr_match = HOURS_RE.search(time_label)
    if hr_match:
        return round(float(hr_match.group(1)) * 60)
    digits = re.search(r"\b(\d+)\b", time_label)
    return int(digits.group(1)) if digits else None


def _split_csv_or_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if not text or text.lower() == "none":
        return []
    return [part.strip() for part in text.split(",") if part.strip()]


def parse_lesson_markdown(
    doc_path: Path,
    repo_root: Path,
    phase_slug: str,
    lesson_slug: str,
    source: Literal["phases", "custom-tracks"],
) -> LessonSummary:
    """Parse lesson title, hook, language targets, prerequisites, and time estimate."""
    raw = doc_path.read_text(encoding="utf-8", errors="replace")
    fm, body = _parse_frontmatter(raw)

    title: str | None = str(fm["title"]).strip() if fm.get("title") else None
    hook: str | None = str(fm["hook"]).strip() if fm.get("hook") else None
    meta: dict[str, str] = {}

    for line in body.splitlines()[:40]:
        stripped = line.strip()
        if not title:
            h1 = H1_RE.match(stripped)
            if h1:
                title = h1.group(1).strip()
                continue
        if not hook:
            hook_m = HOOK_RE.match(stripped)
            if hook_m:
                hook = hook_m.group(1).strip()
                continue
        bold_m = BOLD_META_RE.match(stripped)
        if bold_m:
            meta[bold_m.group(1).strip().lower()] = bold_m.group(2).strip()

    lesson_type = meta.get("type") or (str(fm["type"]).strip() if fm.get("type") else None)
    languages = _split_csv_or_list(meta.get("languages") or fm.get("languages"))
    prerequisites = _split_csv_or_list(meta.get("prerequisites") or fm.get("prerequisites"))
    time_label = meta.get("time") or (str(fm["time"]).strip() if fm.get("time") else None)
    if not time_label and fm.get("duration"):
        time_label = str(fm["duration"]).strip()

    lesson_dir = doc_path.parent.parent if doc_path.parent.name == "docs" else doc_path.parent
    return LessonSummary(
        slug=lesson_slug,
        title=title or _humanize_slug(lesson_slug),
        phase_slug=phase_slug,
        source=source,
        lesson_type=lesson_type,
        languages=languages,
        prerequisites=prerequisites,
        estimated_minutes=_parse_estimated_minutes(time_label),
        time_label=time_label,
        hook=hook,
        doc_path=doc_path.relative_to(repo_root).as_posix(),
        has_code=(lesson_dir / "code").is_dir(),
        has_quiz=(lesson_dir / "quiz.json").is_file(),
        has_outputs=(lesson_dir / "outputs").is_dir(),
    )


def _scan_phases_root(repo_root: Path) -> list[PhaseSummary]:
    phases_dir = repo_root / "phases"
    if not phases_dir.is_dir():
        return []

    phases: list[PhaseSummary] = []
    for phase_dir in sorted(phases_dir.iterdir()):
        if not phase_dir.is_dir() or phase_dir.name.startswith((".", "_")):
            continue
        match = PHASE_DIR_RE.match(phase_dir.name)
        phase_num = int(match.group(1)) if match else None
        lessons: list[LessonSummary] = []
        for lesson_dir in sorted(phase_dir.iterdir()):
            if not lesson_dir.is_dir() or lesson_dir.name.startswith((".", "_")):
                continue
            doc = lesson_dir / "docs" / "en.md"
            if not doc.is_file():
                continue
            lessons.append(
                parse_lesson_markdown(doc, repo_root, phase_dir.name, lesson_dir.name, "phases")
            )
        total_minutes = sum(item.estimated_minutes or 0 for item in lessons)
        phases.append(
            PhaseSummary(
                slug=phase_dir.name,
                phase_number=phase_num,
                title=_humanize_slug(phase_dir.name),
                source="phases",
                lesson_count=len(lessons),
                total_estimated_minutes=total_minutes,
                lessons=lessons,
            )
        )
    return phases


def _scan_custom_tracks_root(repo_root: Path) -> list[PhaseSummary]:
    tracks_dir = repo_root / "custom-tracks"
    if not tracks_dir.is_dir():
        return []

    tracks: list[PhaseSummary] = []
    for track_dir in sorted(tracks_dir.iterdir()):
        if not track_dir.is_dir() or track_dir.name.startswith((".", "_")):
            continue
        lessons: list[LessonSummary] = []
        for child in sorted(track_dir.iterdir()):
            if child.name.startswith((".", "_")):
                continue
            if child.is_dir():
                candidate = child / "docs" / "en.md"
                if not candidate.is_file():
                    candidate = child / "README.md"
                if candidate.is_file():
                    lessons.append(
                        parse_lesson_markdown(candidate, repo_root, track_dir.name, child.name, "custom-tracks")
                    )
            elif child.is_file() and child.suffix.lower() == ".md" and child.name.lower() != "readme.md":
                lessons.append(
                    parse_lesson_markdown(child, repo_root, track_dir.name, child.stem, "custom-tracks")
                )
        if not lessons and (track_dir / "README.md").is_file():
            lessons.append(
                parse_lesson_markdown(track_dir / "README.md", repo_root, track_dir.name, track_dir.name, "custom-tracks")
            )
        total_minutes = sum(item.estimated_minutes or 0 for item in lessons)
        tracks.append(
            PhaseSummary(
                slug=track_dir.name,
                phase_number=None,
                title=_humanize_slug(track_dir.name),
                source="custom-tracks",
                lesson_count=len(lessons),
                total_estimated_minutes=total_minutes,
                lessons=lessons,
            )
        )
    return tracks


def scan_curriculum(
    repo_root: Path = REPO_ROOT,
    source: Literal["all", "phases", "custom-tracks"] = "all",
) -> CurriculumResponse:
    """Scan `phases/` and `custom-tracks/` into a unified curriculum index."""
    phases: list[PhaseSummary] = []
    sources: list[str] = []
    if source in ("all", "phases"):
        phases.extend(_scan_phases_root(repo_root))
        sources.append("phases")
    if source in ("all", "custom-tracks"):
        phases.extend(_scan_custom_tracks_root(repo_root))
        sources.append("custom-tracks")

    total_lessons = sum(p.lesson_count for p in phases)
    total_minutes = sum(p.total_estimated_minutes for p in phases)
    return CurriculumResponse(
        generated_at=datetime.now(timezone.utc).isoformat(),
        total_phases=len(phases),
        total_lessons=total_lessons,
        total_estimated_minutes=total_minutes,
        sources=sources,
        phases=phases,
    )


def load_telemetry_runs(
    repo_root: Path = REPO_ROOT,
    limit: int = 20,
    include_latest_detail: bool = True,
) -> TelemetryRunsResponse:
    """Load telemetry run index and optionally the newest run's full report."""
    runs_dir = repo_root / "learning-artifacts" / "runs"
    rel_runs_dir = runs_dir.relative_to(repo_root).as_posix()
    if not runs_dir.is_dir():
        return TelemetryRunsResponse(runs_dir=rel_runs_dir, total_runs=0, runs=[], latest_run=None)

    summaries: list[TelemetryRunSummary] = []
    index_path = runs_dir / "index.json"
    if index_path.is_file():
        try:
            index_data = json.loads(index_path.read_text(encoding="utf-8"))
            for item in index_data.get("runs", []):
                summaries.append(TelemetryRunSummary.model_validate(item))
        except (json.JSONDecodeError, ValueError):
            summaries = []

    if not summaries:
        for run_path in sorted(runs_dir.glob("run_*.json"), reverse=True):
            try:
                data = json.loads(run_path.read_text(encoding="utf-8"))
                s = data.get("summary", {})
                summaries.append(
                    TelemetryRunSummary(
                        run_id=data["run_id"],
                        file=run_path.name,
                        timestamp_utc=data["timestamp_utc"],
                        git_commit=(data.get("git") or {}).get("short_commit"),
                        mode=(data.get("config") or {}).get("mode", "unknown"),
                        suite=(data.get("config") or {}).get("suite", "unknown"),
                        overall_status=s.get("overall_status", "unknown"),
                        pass_rate=float(s.get("pass_rate", 0.0)),
                        total_duration_ms=int(s.get("total_duration_ms", 0)),
                        stages_passed=int(s.get("stages_passed", 0)),
                        stages_total=int(s.get("stages_total", 0)),
                    )
                )
            except (json.JSONDecodeError, KeyError, ValueError):
                continue

    limited = summaries[: max(1, limit)] if summaries else []
    latest_detail: TelemetryRunDetail | None = None
    if include_latest_detail and limited:
        latest_path = runs_dir / limited[0].file
        if latest_path.is_file():
            try:
                raw_detail = json.loads(latest_path.read_text(encoding="utf-8"))
                latest_detail = TelemetryRunDetail.model_validate(raw_detail)
            except (json.JSONDecodeError, ValueError):
                latest_detail = None

    return TelemetryRunsResponse(
        runs_dir=rel_runs_dir,
        total_runs=len(summaries),
        runs=limited,
        latest_run=latest_detail,
    )


def _load_run_detail(runs_dir: Path, filename: str) -> TelemetryRunDetail | None:
    path = runs_dir / filename
    if not path.is_file():
        return None
    try:
        return TelemetryRunDetail.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, ValueError):
        return None


def compare_telemetry_runs(
    repo_root: Path = REPO_ROOT,
    base_run_id: str | None = None,
    target_run_id: str | None = None,
) -> RunCompareResponse:
    """Compare two telemetry runs (defaulting to latest vs previous) and compute deltas."""
    runs_resp = load_telemetry_runs(repo_root=repo_root, limit=200, include_latest_detail=False)
    runs = runs_resp.runs
    if not runs:
        return RunCompareResponse(has_comparison=False)

    by_id = {item.run_id: item for item in runs}
    if target_run_id is not None:
        if target_run_id not in by_id:
            raise KeyError(f"Unknown target run_id: {target_run_id}")
        target_summary = by_id[target_run_id]
    else:
        target_summary = runs[0]

    if base_run_id is not None:
        if base_run_id not in by_id:
            raise KeyError(f"Unknown base run_id: {base_run_id}")
        base_summary = by_id[base_run_id]
    else:
        base_summary = runs[1] if len(runs) >= 2 else runs[0]

    runs_dir = repo_root / "learning-artifacts" / "runs"
    base_detail = _load_run_detail(runs_dir, base_summary.file)
    target_detail = _load_run_detail(runs_dir, target_summary.file)

    has_comparison = base_summary.run_id != target_summary.run_id
    base_tests = int((base_detail.summary if base_detail else {}).get("tests_total", 0))
    target_tests = int((target_detail.summary if target_detail else {}).get("tests_total", 0))

    base_llm = base_detail.llm_telemetry if base_detail else None
    target_llm = target_detail.llm_telemetry if target_detail else None
    base_tokens = base_llm.total_tokens if base_llm else base_summary.total_tokens
    target_tokens = target_llm.total_tokens if target_llm else target_summary.total_tokens
    base_cost = base_llm.estimated_cost_usd if base_llm else base_summary.estimated_cost_usd
    target_cost = target_llm.estimated_cost_usd if target_llm else target_summary.estimated_cost_usd
    base_p95 = base_llm.latency_p95_ms if base_llm else base_summary.latency_p95_ms
    target_p95 = target_llm.latency_p95_ms if target_llm else target_summary.latency_p95_ms
    base_eval_pr = base_llm.eval_pass_rate if base_llm else (base_summary.eval_pass_rate or 0.0)
    target_eval_pr = target_llm.eval_pass_rate if target_llm else (target_summary.eval_pass_rate or 0.0)

    base_projs = {p.id: p for p in (base_detail.projects if base_detail else [])}
    target_projs = {p.id: p for p in (target_detail.projects if target_detail else [])}
    project_deltas: list[ProjectDelta] = []
    for pid in sorted(set(base_projs) | set(target_projs)):
        bp = base_projs.get(pid)
        tp = target_projs.get(pid)
        b_dur = bp.duration_ms if bp else 0
        t_dur = tp.duration_ms if tp else 0
        b_passed = sum(1 for s in bp.stages if s.status == "pass") if bp else 0
        t_passed = sum(1 for s in tp.stages if s.status == "pass") if tp else 0
        project_deltas.append(
            ProjectDelta(
                project_id=pid,
                title=(tp or bp).title if (tp or bp) else pid,
                base_status=bp.status if bp else None,
                target_status=tp.status if tp else None,
                base_duration_ms=b_dur,
                target_duration_ms=t_dur,
                duration_delta_ms=t_dur - b_dur,
                stages_passed_delta=t_passed - b_passed,
            )
        )

    return RunCompareResponse(
        has_comparison=has_comparison,
        base_run=base_summary,
        target_run=target_summary,
        duration_delta_ms=target_summary.total_duration_ms - base_summary.total_duration_ms,
        pass_rate_delta=round(target_summary.pass_rate - base_summary.pass_rate, 2),
        tests_delta=target_tests - base_tests,
        stages_passed_delta=target_summary.stages_passed - base_summary.stages_passed,
        token_delta=target_tokens - base_tokens,
        cost_delta_usd=round(target_cost - base_cost, 6),
        latency_p95_delta_ms=round(target_p95 - base_p95, 2),
        eval_pass_rate_delta=round(target_eval_pr - base_eval_pr, 2),
        project_deltas=project_deltas,
    )


def _parse_markdown_table(lines: list[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        if re.match(r"^\|[\s:|-]+\|$", stripped):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        rows.append(cells)
    return rows


def _parse_roadmap(roadmap_path: Path) -> tuple[list[RoadmapPhaseProgress], dict[str, int]]:
    if not roadmap_path.is_file():
        return [], {"total": 0, "complete": 0, "in_progress": 0, "planned": 0}

    phases: list[RoadmapPhaseProgress] = []
    current: dict[str, Any] | None = None

    for line in roadmap_path.read_text(encoding="utf-8", errors="replace").splitlines():
        phase_m = ROADMAP_PHASE_RE.match(line.strip())
        if phase_m:
            if current is not None:
                phases.append(RoadmapPhaseProgress(**current))
            current = {
                "phase": f"Phase {int(phase_m.group(1))}",
                "title": phase_m.group(2).strip(),
                "status": STATUS_MAP[phase_m.group(3)],
                "lessons_total": 0,
                "lessons_complete": 0,
                "lessons_in_progress": 0,
                "lessons_planned": 0,
            }
            continue
        if current is not None:
            row_m = ROADMAP_ROW_RE.match(line.strip())
            if row_m:
                current["lessons_total"] += 1
                lesson_status = STATUS_MAP[row_m.group(2)]
                if lesson_status == "complete":
                    current["lessons_complete"] += 1
                elif lesson_status == "in-progress":
                    current["lessons_in_progress"] += 1
                else:
                    current["lessons_planned"] += 1

    if current is not None:
        phases.append(RoadmapPhaseProgress(**current))

    summary = {
        "total": sum(p.lessons_total for p in phases),
        "complete": sum(p.lessons_complete for p in phases),
        "in_progress": sum(p.lessons_in_progress for p in phases),
        "planned": sum(p.lessons_planned for p in phases),
    }
    return phases, summary


def load_progress(repo_root: Path = REPO_ROOT) -> ProgressResponse:
    """Parse LEARNING.md checklists/tables + ROADMAP.md and cross-reference telemetry."""
    learning_path = repo_root / "LEARNING.md"
    rel_learning = learning_path.relative_to(repo_root).as_posix()

    mission_lines: list[str] = []
    placement: dict[str, str] = {}
    checklists: list[ChecklistItem] = []
    path_entries: list[LearningPathEntry] = []
    progress_log: list[ProgressLogEntry] = []

    if learning_path.is_file():
        text = learning_path.read_text(encoding="utf-8", errors="replace")
        current_section: str | None = None
        section_lines: dict[str, list[str]] = {}

        for line in text.splitlines():
            heading_m = re.match(r"^##\s+(.+)$", line.strip())
            if heading_m:
                current_section = heading_m.group(1).strip()
                section_lines.setdefault(current_section, [])
                continue
            if current_section:
                section_lines[current_section].append(line)

            check_m = CHECKLIST_RE.match(line)
            if check_m:
                checklists.append(
                    ChecklistItem(
                        text=check_m.group(2).strip(),
                        completed=check_m.group(1).lower() == "x",
                        section=current_section,
                    )
                )

        mission_lines = [ln.strip() for ln in section_lines.get("Mission", []) if ln.strip()]
        for ln in section_lines.get("Placement", []):
            kv_m = re.match(r"^\s*[-*]\s+([^:]+):\s*(.+)$", ln)
            if kv_m:
                placement[kv_m.group(1).strip()] = kv_m.group(2).strip()

        for idx, cells in enumerate(_parse_markdown_table(section_lines.get("Path", []))):
            if idx == 0 and cells and cells[0].lower() == "phase":
                continue
            if len(cells) >= 3:
                path_entries.append(
                    LearningPathEntry(
                        phase=cells[0],
                        name=cells[1],
                        status=cells[2],
                        estimated_hours=cells[3] if len(cells) > 3 else None,
                    )
                )

        for idx, cells in enumerate(_parse_markdown_table(section_lines.get("Progress log", []))):
            if idx == 0 and cells and cells[0].lower() == "date":
                continue
            if len(cells) >= 4:
                progress_log.append(
                    ProgressLogEntry(date=cells[0], lesson=cells[1], quiz=cells[2], note=cells[3])
                )

    roadmap_phases, roadmap_summary = _parse_roadmap(repo_root / "ROADMAP.md")
    telemetry = load_telemetry_runs(repo_root=repo_root, limit=1, include_latest_detail=True)
    cross_refs: list[ProjectTelemetryCrossRef] = []
    latest_run_id: str | None = None

    if telemetry.latest_run is not None:
        latest_run_id = telemetry.latest_run.run_id
        for proj in telemetry.latest_run.projects:
            total = len(proj.stages)
            passed = sum(1 for st in proj.stages if st.status == "pass")
            pct = round((passed / total) * 100, 2) if total else 0.0
            cross_refs.append(
                ProjectTelemetryCrossRef(
                    project_id=proj.id,
                    title=proj.title,
                    latest_status=proj.status,
                    stages_passed=passed,
                    stages_total=total,
                    completion_pct=pct,
                )
            )

    return ProgressResponse(
        learning_file_present=learning_path.is_file(),
        learning_file_path=rel_learning,
        mission="\n".join(mission_lines) if mission_lines else None,
        placement=placement,
        checklists=checklists,
        checklist_completed=sum(1 for item in checklists if item.completed),
        checklist_total=len(checklists),
        learning_path=path_entries,
        progress_log=progress_log,
        roadmap_phases=roadmap_phases,
        roadmap_summary=roadmap_summary,
        latest_run_id=latest_run_id,
        project_stage_completions=cross_refs,
    )
