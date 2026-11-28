"""Unit tests for 01-deterministic-evals."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import EvalCase, estimate_cost_usd, evaluate_case, main, percentile, run_suite


class DeterministicEvalsTests(unittest.TestCase):
    def test_golden_suite_passes_all_cases(self) -> None:
        report = run_suite()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["cases_passed"], 6)
        self.assertEqual(report["pass_rate"], 100.0)
        self.assertGreater(report["total_tokens"], 0)
        self.assertGreater(report["estimated_cost_usd"], 0.0)

    def test_json_subset_detects_mismatched_value(self) -> None:
        case = EvalCase("bad-json", "json_subset", {"tool": "search"}, '{"tool": "delete"}', 100, 20, 10.0)
        res = evaluate_case(case)
        self.assertFalse(res["passed"])
        self.assertIn("mismatched keys", res["reason"])

    def test_invalid_json_returns_descriptive_reason(self) -> None:
        case = EvalCase("broken-json", "json_subset", {"a": 1}, "{not-json", 50, 10, 5.0)
        res = evaluate_case(case)
        self.assertFalse(res["passed"])
        self.assertIn("invalid json", res["reason"])

    def test_percentile_and_cost_math(self) -> None:
        self.assertEqual(percentile([10.0, 20.0, 30.0, 40.0], 50), 25.0)
        self.assertEqual(percentile([10.0, 20.0, 30.0, 40.0], 95), 38.5)
        self.assertEqual(estimate_cost_usd(1000, 500), 0.0045)

    def test_cli_writes_json_report_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "eval.json"
            exit_code = main(["--json-report", str(out)])
            self.assertEqual(exit_code, 0)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["suite"], "01-deterministic-evals")
            self.assertEqual(payload["cases_total"], 6)


if __name__ == "__main__":
    unittest.main()
