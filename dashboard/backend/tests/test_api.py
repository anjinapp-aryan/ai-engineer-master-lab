"""API and indexer tests for the local-first dashboard backend."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import time
import unittest

from fastapi.testclient import TestClient

from dashboard.backend.indexer import compare_telemetry_runs, load_progress, scan_curriculum
from dashboard.backend.main import app


class DashboardApiTests(unittest.TestCase):
    """Verify FastAPI endpoints and Markdown/telemetry indexers."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def test_health_endpoint(self) -> None:
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "ok")
        self.assertTrue(body["repo_root"])
        self.assertIn("git_commit", body)
        self.assertIn("git_branch", body)
        self.assertIn("git_dirty", body)

    def test_curriculum_endpoint_indexes_upstream_phases(self) -> None:
        resp = self.client.get("/api/v1/curriculum")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreaterEqual(data["total_phases"], 20)
        self.assertGreaterEqual(data["total_lessons"], 542)
        first_phase = data["phases"][0]
        self.assertEqual(first_phase["slug"], "00-setup-and-tooling")
        self.assertGreater(first_phase["lesson_count"], 0)
        first_lesson = first_phase["lessons"][0]
        self.assertIn("Python", first_lesson["languages"])
        self.assertIsNotNone(first_lesson["estimated_minutes"])

    def test_curriculum_parses_custom_track_yaml_frontmatter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            track_lesson = root / "custom-tracks" / "01-evals" / "01-latency-probe.md"
            track_lesson.parent.mkdir(parents=True)
            track_lesson.write_text(
                "---\n"
                "title: Latency Probe\n"
                "type: Build\n"
                "languages: Python, TypeScript\n"
                "time: 30 minutes\n"
                "---\n\n"
                "> Measure tail latency before optimizing.\n",
                encoding="utf-8",
            )
            result = scan_curriculum(repo_root=root, source="custom-tracks")
            self.assertEqual(result.total_phases, 1)
            self.assertEqual(result.total_lessons, 1)
            lesson = result.phases[0].lessons[0]
            self.assertEqual(lesson.title, "Latency Probe")
            self.assertEqual(lesson.languages, ["Python", "TypeScript"])
            self.assertEqual(lesson.estimated_minutes, 30)

    def test_telemetry_runs_endpoint(self) -> None:
        resp = self.client.get("/api/v1/telemetry/runs")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreaterEqual(data["total_runs"], 1)
        self.assertTrue(data["runs"])
        latest = data["latest_run"]
        self.assertIsNotNone(latest)
        self.assertIn("summary", latest)
        self.assertIn("projects", latest)
        self.assertGreater(len(latest["projects"]), 0)

    def test_progress_endpoint_and_learning_md_parser(self) -> None:
        resp = self.client.get("/api/v1/progress")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreaterEqual(data["roadmap_summary"]["total"], 542)
        self.assertGreater(len(data["project_stage_completions"]), 0)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "LEARNING.md").write_text(
                "# My AI Engineering Path\n\n"
                "## Mission\nShip reliable local agents.\n\n"
                "## Placement\n- Date: 2026-11-28\n- Entry point: Phase 5: NLP\n\n"
                "## Path\n"
                "| Phase | Name | Status | Est. hours |\n"
                "|-------|------|--------|------------|\n"
                "| 00 | Setup & Tooling | Done | 16 |\n"
                "| 05 | NLP | Do | 20 |\n\n"
                "## Checklist\n"
                "- [x] Complete Phase 00\n"
                "- [ ] Complete Phase 05\n",
                encoding="utf-8",
            )
            (root / "learning-artifacts" / "runs").mkdir(parents=True)
            (root / "learning-artifacts" / "runs" / "run_1.json").write_text(
                json.dumps({
                    "run_id": "run_1",
                    "timestamp_utc": "2026-11-28T00:00:00+00:00",
                    "projects": [{
                        "id": "demo",
                        "title": "Demo",
                        "status": "pass",
                        "stages": [{"id": "s1", "number": 1, "language": "python", "status": "pass"}],
                    }],
                }),
                encoding="utf-8",
            )
            parsed = load_progress(repo_root=root)
            self.assertTrue(parsed.learning_file_present)
            self.assertEqual(parsed.mission, "Ship reliable local agents.")
            self.assertEqual(parsed.checklist_completed, 1)
            self.assertEqual(parsed.checklist_total, 2)
            self.assertEqual(len(parsed.learning_path), 2)
            self.assertEqual(parsed.project_stage_completions[0].completion_pct, 100.0)

    def test_runner_execute_dry_run_and_poll(self) -> None:
        resp = self.client.post(
            "/api/v1/runner/execute",
            json={"target": "test", "suite": "smoke", "dry_run": True},
        )
        self.assertEqual(resp.status_code, 202)
        payload = resp.json()
        job_id = payload["job_id"]

        final_job = None
        for _ in range(30):
            poll = self.client.get(f"/api/v1/runner/jobs/{job_id}")
            self.assertEqual(poll.status_code, 200)
            final_job = poll.json()
            if final_job["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)

        self.assertIsNotNone(final_job)
        self.assertEqual(final_job["status"], "completed")
        self.assertEqual(final_job["exit_code"], 0)
        self.assertTrue(any("run_telemetry.py" in line for line in final_job["logs"]))

    def test_runner_sync_dry_run_and_poll(self) -> None:
        resp = self.client.post(
            "/api/v1/runner/execute",
            json={"target": "sync", "dry_run": True},
        )
        self.assertEqual(resp.status_code, 202)
        job_id = resp.json()["job_id"]
        final_job = None
        for _ in range(30):
            poll = self.client.get(f"/api/v1/runner/jobs/{job_id}")
            final_job = poll.json()
            if final_job["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)
        self.assertIsNotNone(final_job)
        self.assertEqual(final_job["status"], "completed")
        self.assertEqual(final_job["exit_code"], 0)
        self.assertTrue(any("sync_upstream.sh" in line for line in final_job["logs"]))

    def test_runner_unknown_job_returns_404(self) -> None:
        resp = self.client.get("/api/v1/runner/jobs/nonexistent")
        self.assertEqual(resp.status_code, 404)

    def test_curriculum_indexes_custom_capstone_track(self) -> None:
        resp = self.client.get("/api/v1/curriculum?source=custom-tracks")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        tracks = {p["slug"]: p for p in data["phases"]}
        self.assertIn("agent-eval-reliability", tracks)
        track = tracks["agent-eval-reliability"]
        self.assertEqual(track["lesson_count"], 5)
        slugs = [lesson["slug"] for lesson in track["lessons"]]
        self.assertIn("04-mcp-server-tools", slugs)
        self.assertIn("05-agentic-rag-evals", slugs)
        for lesson in track["lessons"]:
            self.assertTrue(lesson["has_code"])
            self.assertTrue(lesson["has_quiz"])
            self.assertTrue(lesson["has_outputs"])
            self.assertIn("Python", lesson["languages"])

    def test_compare_telemetry_runs_deltas_and_404(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs_dir = root / "learning-artifacts" / "runs"
            runs_dir.mkdir(parents=True)
            run1 = {
                "run_id": "run_1",
                "timestamp_utc": "2026-11-28T01:00:00+00:00",
                "git": {"short_commit": "aaa111"},
                "config": {"mode": "benchmark", "suite": "baseline"},
                "projects": [{"id": "p1", "title": "P1", "status": "pass", "duration_ms": 500, "stages": [{"id": "s1", "number": 1, "language": "python", "status": "pass"}]}],
                "summary": {"overall_status": "pass", "pass_rate": 100.0, "total_duration_ms": 1000, "stages_passed": 1, "stages_total": 1, "tests_total": 10},
                "llm_telemetry": {"enabled": True, "total_tokens": 1000, "estimated_cost_usd": 0.002, "latency_p95_ms": 20.0, "eval_pass_rate": 95.0},
            }
            run2 = {
                "run_id": "run_2",
                "timestamp_utc": "2026-11-28T02:00:00+00:00",
                "git": {"short_commit": "bbb222"},
                "config": {"mode": "benchmark", "suite": "baseline"},
                "projects": [{"id": "p1", "title": "P1", "status": "pass", "duration_ms": 420, "stages": [{"id": "s1", "number": 1, "language": "python", "status": "pass"}]}],
                "summary": {"overall_status": "pass", "pass_rate": 100.0, "total_duration_ms": 850, "stages_passed": 1, "stages_total": 1, "tests_total": 12},
                "llm_telemetry": {"enabled": True, "total_tokens": 1400, "estimated_cost_usd": 0.003, "latency_p95_ms": 25.0, "eval_pass_rate": 100.0},
            }
            (runs_dir / "run_1.json").write_text(json.dumps(run1), encoding="utf-8")
            (runs_dir / "run_2.json").write_text(json.dumps(run2), encoding="utf-8")

            cmp = compare_telemetry_runs(repo_root=root)
            self.assertTrue(cmp.has_comparison)
            self.assertEqual(cmp.base_run.run_id, "run_1")
            self.assertEqual(cmp.target_run.run_id, "run_2")
            self.assertEqual(cmp.duration_delta_ms, -150)
            self.assertEqual(cmp.tests_delta, 2)
            self.assertEqual(cmp.token_delta, 400)
            self.assertAlmostEqual(cmp.cost_delta_usd, 0.001, places=6)
            self.assertEqual(cmp.eval_pass_rate_delta, 5.0)
            self.assertEqual(cmp.project_deltas[0].duration_delta_ms, -80)

        resp_404 = self.client.get("/api/v1/telemetry/runs/compare?base=does-not-exist")
        self.assertEqual(resp_404.status_code, 404)


if __name__ == "__main__":
    unittest.main()
