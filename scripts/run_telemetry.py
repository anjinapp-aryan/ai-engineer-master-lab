#!/usr/bin/env python3
"""Telemetry wrapper for repository audits and project grading suites.

Runs baseline curriculum audits and `scripts/project_test.py`, tracks per-suite
and per-stage latency, captures Git metadata and error traces, includes LLM
token/cost placeholder fields, and optionally persists structured JSON runs
under `learning-artifacts/runs/run_<timestamp>.json` alongside `index.json`.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RUNS_DIR = REPO_ROOT / "learning-artifacts" / "runs"

# Verified cross-platform Python & Node.js baseline projects (100% pass on Windows + POSIX).
BASELINE_PROJECTS = (
    "agent-budget-planner",
    "agent-trace-debugger",
    "binary-inspector",
    "bookmark-path-organizer",
    "calendar-focus-planner",
    "catalog-record-linker",
    "chart-storyboard-builder",
    "community-learning-path-finder",
    "csv-repair-workbench",
    "database-migration-rehearsal",
    "dataset-contract-gate",
    "dataset-split-auditor",
    "decision-tradeoff-explorer",
    "diagram-reading-companion",
    "doc-qa-with-citations",
    "document-extraction-desk",
    "field-notes-map-builder",
    "glossary-hovercard-publisher",
    "infrastructure-plan-explainer",
    "json-schema-output-guard",
    "local-model-eval-harness",
    "meeting-notes-to-actions",
    "multi-agent-code-review-panel",
    "plain-language-rewrite-desk",
    "prompt-regression-tester",
    "report-judge",
    "retrieval-evaluation-lab",
    "self-improving-skill-loop",
    "sensitive-text-redaction-gate",
    "service-ownership-navigator",
    "skill-router",
    "subtitle-localization-desk",
    "support-agent-with-google-adk",
    "tool-contract-migration-checker",
    "typed-workflow-agent-with-mastra",
    "ui-string-localization-workbench",
    "vocabulary-autocomplete-pad",
    "workflow-hooks",
    "workshop-materials-planner",
)

AUDIT_SPECS = (
    ("audit_lessons", ("scripts/audit_lessons.py",)),
    ("audit_certifications", ("scripts/audit_certifications.py",)),
    ("check_readme_counts", ("scripts/check_readme_counts.py",)),
)


def git_metadata() -> dict[str, Any]:
    """Return current Git commit, branch, and working-tree dirty state."""
    def _git(*args: str) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""

    commit = _git("rev-parse", "HEAD")
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    dirty = bool(_git("status", "--porcelain"))
    return {
        "commit": commit or None,
        "short_commit": commit[:9] if commit else None,
        "branch": branch or None,
        "dirty": dirty,
    }


def run_audit(name: str, script_args: tuple[str, ...]) -> dict[str, Any]:
    """Execute one repository audit script and record latency and status."""
    started = time.monotonic()
    cmd = [sys.executable, *script_args]
    proc = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    duration_ms = round((time.monotonic() - started) * 1000)
    combined = "\n".join(part.strip() for part in (proc.stdout, proc.stderr) if part.strip())
    last_line = combined.splitlines()[-1] if combined else ""
    passed = proc.returncode == 0
    return {
        "name": name,
        "command": " ".join(script_args),
        "status": "pass" if passed else "fail",
        "exit_code": proc.returncode,
        "duration_ms": duration_ms,
        "summary": last_line,
        "error_trace": None if passed else combined[-4000:],
    }


def grade_projects(project_ids: list[str] | None, strict: bool, verbose: bool) -> list[dict[str, Any]]:
    """Invoke `scripts/project_test.py` and normalize per-project/stage telemetry."""
    targets: list[list[str]] = [["--all"]] if project_ids is None else [[pid] for pid in project_ids]
    entries: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="aifs-telemetry-") as tmp_dir:
        tmp_root = Path(tmp_dir)
        for index, target_args in enumerate(targets):
            report_path = tmp_root / f"report_{index}.json"
            cmd = [
                sys.executable,
                "scripts/project_test.py",
                *target_args,
                "--solution",
                "--report",
                str(report_path),
            ]
            if strict:
                cmd.append("--strict")
            if verbose:
                cmd.append("--verbose")

            started = time.monotonic()
            proc = subprocess.run(
                cmd,
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            wall_ms = round((time.monotonic() - started) * 1000)

            if not report_path.is_file():
                label = target_args[0]
                err = (proc.stderr or proc.stdout).strip()[-4000:]
                entries.append({
                    "id": label,
                    "title": label,
                    "mode": "solution",
                    "status": "fail",
                    "duration_ms": wall_ms,
                    "all_stages_passed": False,
                    "stages": [],
                    "error_trace": err or f"project_test.py exited {proc.returncode} without report",
                })
                continue

            report_data = json.loads(report_path.read_text(encoding="utf-8"))
            for proj in report_data.get("projects", []):
                stages = []
                for stage in proj.get("stages", []):
                    stage_status = stage.get("status", "fail")
                    reason = stage.get("reason", "")
                    stages.append({
                        "id": stage.get("id"),
                        "number": stage.get("number"),
                        "language": stage.get("language"),
                        "status": stage_status,
                        "tests": stage.get("tests", 0),
                        "skipped_tests": stage.get("skippedTests", 0),
                        "duration_ms": stage.get("durationMs", 0),
                        "error_trace": reason if stage_status != "pass" and reason else None,
                    })
                proj_failed = any(s["status"] == "fail" or (strict and s["status"] == "skip") for s in stages)
                proj_duration = sum(s["duration_ms"] for s in stages) or wall_ms
                entries.append({
                    "id": proj.get("id"),
                    "title": proj.get("title"),
                    "mode": proj.get("mode", "solution"),
                    "status": "fail" if proj_failed else "pass",
                    "duration_ms": proj_duration,
                    "all_stages_passed": bool(proj.get("allStagesPassed", False)),
                    "stages": stages,
                    "error_trace": None if not proj_failed else (proc.stderr.strip()[-2000:] or None),
                })
    return entries


def build_summary(audits: list[dict[str, Any]], projects: list[dict[str, Any]], total_ms: int, strict: bool) -> dict[str, Any]:
    """Aggregate pass/fail/skip counts and pass rate across audits and projects."""
    audits_passed = sum(1 for a in audits if a["status"] == "pass")
    audits_failed = len(audits) - audits_passed

    all_stages = [stage for proj in projects for stage in proj.get("stages", [])]
    stages_passed = sum(1 for s in all_stages if s["status"] == "pass")
    stages_failed = sum(1 for s in all_stages if s["status"] == "fail")
    stages_skipped = sum(1 for s in all_stages if s["status"] == "skip")
    tests_total = sum(int(s.get("tests", 0)) for s in all_stages)

    projects_passed = sum(1 for p in projects if p["status"] == "pass")
    projects_failed = len(projects) - projects_passed

    denominator = len(all_stages) if all_stages else len(audits)
    numerator = stages_passed if all_stages else audits_passed
    pass_rate = round((numerator / denominator) * 100, 2) if denominator else 100.0

    failed = audits_failed > 0 or projects_failed > 0 or stages_failed > 0 or (strict and stages_skipped > 0)
    return {
        "overall_status": "fail" if failed else "pass",
        "total_duration_ms": total_ms,
        "audits_total": len(audits),
        "audits_passed": audits_passed,
        "audits_failed": audits_failed,
        "projects_total": len(projects),
        "projects_passed": projects_passed,
        "projects_failed": projects_failed,
        "stages_total": len(all_stages),
        "stages_passed": stages_passed,
        "stages_failed": stages_failed,
        "stages_skipped": stages_skipped,
        "tests_total": tests_total,
        "pass_rate": pass_rate,
    }


def persist_run(runs_dir: Path, payload: dict[str, Any]) -> tuple[Path, Path]:
    """Write `run_<timestamp>.json` and update `index.json` summary manifest."""
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_file = runs_dir / f"{payload['run_id']}.json"
    run_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    index_path = runs_dir / "index.json"
    if index_path.is_file():
        try:
            index_data = json.loads(index_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            index_data = {"schema_version": "1.0", "runs": []}
    else:
        index_data = {"schema_version": "1.0", "runs": []}

    runs_list = [entry for entry in index_data.get("runs", []) if entry.get("run_id") != payload["run_id"]]
    summary = payload["summary"]
    runs_list.insert(0, {
        "run_id": payload["run_id"],
        "file": run_file.name,
        "timestamp_utc": payload["timestamp_utc"],
        "git_commit": payload["git"].get("short_commit"),
        "mode": payload["config"]["mode"],
        "suite": payload["config"]["suite"],
        "overall_status": summary["overall_status"],
        "pass_rate": summary["pass_rate"],
        "total_duration_ms": summary["total_duration_ms"],
        "stages_passed": summary["stages_passed"],
        "stages_total": summary["stages_total"],
    })
    index_data["schema_version"] = "1.0"
    index_data["updated_at"] = payload["timestamp_utc"]
    index_data["runs"] = runs_list
    index_path.write_text(json.dumps(index_data, indent=2) + "\n", encoding="utf-8")
    return run_file, index_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run repository suites with structured JSON telemetry.")
    parser.add_argument("--mode", choices=("test", "strict", "benchmark"), default="test")
    parser.add_argument("--suite", choices=("baseline", "smoke", "all"), default="baseline")
    parser.add_argument("--projects", nargs="+", help="Explicit project IDs to grade instead of --suite")
    parser.add_argument("--strict", action="store_true", help="Fail on missing runtimes or skipped tests")
    parser.add_argument("--skip-audits", action="store_true", help="Skip lesson/cert/README audits")
    parser.add_argument("--save", action="store_true", help="Persist telemetry run JSON and update index.json")
    parser.add_argument("--runs-dir", default=str(DEFAULT_RUNS_DIR), help="Directory for run JSON and index.json")
    parser.add_argument("--verbose", action="store_true", help="Show underlying runner test output")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    strict = args.strict or args.mode == "strict"
    save = args.save or args.mode == "benchmark"

    if args.projects:
        project_ids: list[str] | None = args.projects
        suite_name = "custom"
    elif args.suite == "all":
        project_ids = None
        suite_name = "all"
    elif args.suite == "smoke":
        project_ids = ["agent-budget-planner"]
        suite_name = "smoke"
    else:
        project_ids = list(BASELINE_PROJECTS)
        suite_name = "baseline"

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    run_id = f"run_{stamp}"
    started = time.monotonic()

    audits = [] if args.skip_audits else [run_audit(name, cmd) for name, cmd in AUDIT_SPECS]
    projects = grade_projects(project_ids, strict=strict, verbose=args.verbose)
    total_ms = round((time.monotonic() - started) * 1000)

    summary = build_summary(audits, projects, total_ms, strict=strict)
    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "run_id": run_id,
        "timestamp_utc": now.isoformat(),
        "git": git_metadata(),
        "environment": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "runner": "scripts/run_telemetry.py",
        },
        "config": {
            "mode": args.mode,
            "suite": suite_name,
            "strict": strict,
            "project_count": len(projects),
        },
        "audits": audits,
        "projects": projects,
        "summary": summary,
        "llm_telemetry": {
            "enabled": False,
            "provider": None,
            "model": None,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "estimated_cost_usd": 0.0,
            "note": "Placeholder for downstream LLM eval modules",
        },
    }

    for audit in audits:
        print(f"[AUDIT] {audit['name']}: {audit['status'].upper()} ({audit['duration_ms']}ms) - {audit['summary']}")
    print(
        f"[PROJECTS] {summary['projects_passed']}/{summary['projects_total']} passed | "
        f"stages {summary['stages_passed']}/{summary['stages_total']} pass, "
        f"{summary['stages_failed']} fail, {summary['stages_skipped']} skip | "
        f"{summary['tests_total']} tests | {summary['total_duration_ms']}ms"
    )
    if summary["overall_status"] != "pass":
        for proj in projects:
            if proj["status"] != "pass":
                failed_stages = [s for s in proj["stages"] if s["status"] != "pass"]
                details = ", ".join(f"stage {s['number']}:{s['status']} ({s['error_trace']})" for s in failed_stages)
                print(f"  [FAIL] {proj['id']}: {details or proj['error_trace']}")

    if save:
        run_file, index_path = persist_run(Path(args.runs_dir), payload)
        print(f"[TELEMETRY] saved {run_file.relative_to(REPO_ROOT).as_posix()}")
        print(f"[TELEMETRY] updated {index_path.relative_to(REPO_ROOT).as_posix()}")

    return 0 if summary["overall_status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
