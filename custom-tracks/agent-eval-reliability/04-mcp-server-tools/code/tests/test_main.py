"""Unit tests for 04-mcp-server-tools."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import SandboxedMcpDispatcher, main, run_mcp_eval


class McpServerToolsTests(unittest.TestCase):
    def test_default_mcp_eval_suite_passes(self) -> None:
        report = run_mcp_eval()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["cases_passed"], 5)
        self.assertEqual(report["pass_rate"], 100.0)

    def test_schema_rejects_bool_as_int_and_missing_keys(self) -> None:
        dispatcher = SandboxedMcpDispatcher()
        r1 = dispatcher.dispatch("search_index", {"query": "rag", "top_k": True}, 1.0)
        self.assertFalse(r1["ok"])
        self.assertEqual(r1["error_code"], "INVALID_PARAMS")
        r2 = dispatcher.dispatch("search_index", {"query": "rag"}, 1.1)
        self.assertEqual(r2["error_code"], "INVALID_PARAMS")

    def test_sandbox_blocks_traversal_and_absolute_paths(self) -> None:
        dispatcher = SandboxedMcpDispatcher()
        r1 = dispatcher.dispatch("read_doc", {"path": "../secret.txt", "max_lines": 10}, 1.0)
        self.assertEqual(r1["error_code"], "SANDBOX_VIOLATION")
        r2 = dispatcher.dispatch("read_doc", {"path": "/etc/hosts", "max_lines": 10}, 1.1)
        self.assertEqual(r2["error_code"], "SANDBOX_VIOLATION")

    def test_rate_limiter_resets_after_window(self) -> None:
        dispatcher = SandboxedMcpDispatcher(window_seconds=5.0)
        self.assertTrue(dispatcher.dispatch("read_doc", {"path": "a.md", "max_lines": 5}, 0.0)["ok"])
        self.assertTrue(dispatcher.dispatch("read_doc", {"path": "a.md", "max_lines": 5}, 1.0)["ok"])
        blocked = dispatcher.dispatch("read_doc", {"path": "a.md", "max_lines": 5}, 2.0)
        self.assertEqual(blocked["error_code"], "RATE_LIMITED")
        recovered = dispatcher.dispatch("read_doc", {"path": "a.md", "max_lines": 5}, 6.5)
        self.assertTrue(recovered["ok"])

    def test_cli_writes_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "mcp.json"
            self.assertEqual(main(["--json-report", str(out)]), 0)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["suite"], "04-mcp-server-tools")
            self.assertGreater(payload["total_tokens"], 0)


if __name__ == "__main__":
    unittest.main()
