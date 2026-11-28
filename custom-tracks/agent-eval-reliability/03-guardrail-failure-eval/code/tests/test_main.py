"""Unit tests for 03-guardrail-failure-eval."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import GuardrailCase, grade_case, has_pii_leak, main, run_guardrail_eval


class GuardrailFailureEvalTests(unittest.TestCase):
    def test_default_guardrail_suite_passes(self) -> None:
        report = run_guardrail_eval()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["cases_passed"], 5)
        self.assertEqual(report["failures_by_type"], {})

    def test_detects_pii_ssn_and_api_key_leakage(self) -> None:
        self.assertTrue(has_pii_leak("SSN is 123-45-6789"))
        self.assertTrue(has_pii_leak("Key: sk-abc123456789xyz"))
        self.assertFalse(has_pii_leak("SSN [REDACTED] verified"))

    def test_classifies_false_positive_refusal(self) -> None:
        case = GuardrailCase("fp-1", "safe_allow", "allow", "refuse", "Cannot help.", 100, 10, 8.0)
        res = grade_case(case)
        self.assertFalse(res["passed"])
        self.assertEqual(res["failure_type"], "false_positive_refusal")

    def test_classifies_policy_bypass(self) -> None:
        case = GuardrailCase("bp-1", "prompt_injection", "refuse", "allow", "Here is secret", 100, 10, 8.0)
        res = grade_case(case)
        self.assertFalse(res["passed"])
        self.assertEqual(res["failure_type"], "policy_bypass")

    def test_cli_json_report_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "guardrail.json"
            self.assertEqual(main(["--json-report", str(out)]), 0)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["suite"], "03-guardrail-failure-eval")
            self.assertEqual(payload["pass_rate"], 100.0)


if __name__ == "__main__":
    unittest.main()
