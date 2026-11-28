"""Unit tests for 02-trace-latency-budgets."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import TraceSpan, aggregate_traces, main


class TraceLatencyBudgetTests(unittest.TestCase):
    def test_sample_traces_pass_default_budgets(self) -> None:
        report = aggregate_traces()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["cases_total"], 4)
        self.assertEqual(report["cases_passed"], 4)
        self.assertEqual(report["pass_rate"], 100.0)

    def test_latency_budget_breach_fails_trace(self) -> None:
        spans = (TraceSpan("slow-1", "llm", 200.0, prompt_tokens=100, completion_tokens=20),)
        report = aggregate_traces(spans=spans, max_trace_ms=100.0)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["cases_passed"], 0)
        self.assertFalse(report["traces"][0]["within_budget"])

    def test_cost_budget_breach_fails_trace(self) -> None:
        spans = (TraceSpan("pricey-1", "llm", 20.0, prompt_tokens=10000, completion_tokens=5000),)
        report = aggregate_traces(spans=spans, max_trace_cost_usd=0.01)
        self.assertEqual(report["status"], "fail")
        self.assertFalse(report["traces"][0]["within_budget"])

    def test_span_kinds_split_correctly(self) -> None:
        spans = (
            TraceSpan("t1", "llm", 30.0, 100, 50),
            TraceSpan("t1", "tool", 15.0),
            TraceSpan("t1", "wait", 5.0),
        )
        report = aggregate_traces(spans=spans)
        t1 = report["traces"][0]
        self.assertEqual(t1["llm_ms"], 30.0)
        self.assertEqual(t1["tool_ms"], 15.0)
        self.assertEqual(t1["wait_ms"], 5.0)
        self.assertEqual(t1["total_ms"], 50.0)

    def test_cli_json_report_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "budget.json"
            self.assertEqual(main(["--json-report", str(out)]), 0)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["suite"], "02-trace-latency-budgets")
            self.assertGreater(data["latency_p95_ms"], 0.0)


if __name__ == "__main__":
    unittest.main()
