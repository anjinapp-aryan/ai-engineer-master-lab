#!/usr/bin/env python3
"""Export static JSON snapshots for read-only Vercel dashboard hosting.

Reads curriculum, progress, telemetry runs, run comparisons, and git status
using `dashboard.backend.indexer` and writes static JSON files under
`dashboard/frontend/public/snapshot/`.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dashboard.backend.indexer import (  # noqa: E402
    compare_telemetry_runs,
    load_progress,
    load_telemetry_runs,
    scan_curriculum,
)
from dashboard.backend.main import _git_health_info  # noqa: E402


DEFAULT_SNAPSHOT_DIR = REPO_ROOT / "dashboard" / "frontend" / "public" / "snapshot"


def export_snapshots(output_dir: Path = DEFAULT_SNAPSHOT_DIR, runs_limit: int = 20) -> dict[str, Path]:
    """Generate static JSON snapshot artifacts for Vercel / static hosting."""
    output_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()

    health_payload: dict[str, Any] = {
        "status": "snapshot",
        "mode": "snapshot",
        "repo_root": "vercel-snapshot",
        "generated_at": generated_at,
        **_git_health_info(),
    }
    curriculum_payload = scan_curriculum(repo_root=REPO_ROOT, source="all").model_dump()
    progress_payload = load_progress(repo_root=REPO_ROOT).model_dump()
    telemetry_payload = load_telemetry_runs(
        repo_root=REPO_ROOT, limit=runs_limit, include_latest_detail=True
    ).model_dump()
    compare_payload = compare_telemetry_runs(repo_root=REPO_ROOT).model_dump()

    files: dict[str, Any] = {
        "health.json": health_payload,
        "curriculum.json": curriculum_payload,
        "progress.json": progress_payload,
        "telemetry.json": telemetry_payload,
        "compare.json": compare_payload,
    }

    written: dict[str, Path] = {}
    for name, data in files.items():
        target = output_dir / name
        target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        written[name] = target
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export static JSON snapshots for Vercel UI deployment.")
    parser.add_argument("--out", type=Path, default=DEFAULT_SNAPSHOT_DIR)
    parser.add_argument("--runs-limit", type=int, default=20)
    args = parser.parse_args(argv)

    written = export_snapshots(output_dir=args.out, runs_limit=args.runs_limit)
    for name, path in written.items():
        print(f"[SNAPSHOT] wrote {path.relative_to(REPO_ROOT).as_posix()} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
