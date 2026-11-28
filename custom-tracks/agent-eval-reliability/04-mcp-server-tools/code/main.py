"""Model Context Protocol (MCP) tool validator, rate limiter, and sandbox evaluator.

Reference: custom-tracks/agent-eval-reliability/04-mcp-server-tools/docs/en.md
Simulates an offline MCP JSON-RPC dispatcher enforcing input schema validation,
sliding-window rate limits, and workspace containment, emitting JSON eval telemetry.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import time
from typing import Any


INPUT_USD_PER_1K = 0.0015
OUTPUT_USD_PER_1K = 0.0060


@dataclass(frozen=True)
class ToolSpec:
    name: str
    required_types: dict[str, type]
    max_calls_per_window: int
    sandboxed_path_arg: str | None = None


@dataclass(frozen=True)
class McpEvalCall:
    call_id: str
    tool: str
    arguments: dict[str, Any]
    timestamp_s: float
    expected_ok: bool
    expected_error_code: str | None
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float


TOOL_REGISTRY: dict[str, ToolSpec] = {
    "read_doc": ToolSpec(
        name="read_doc",
        required_types={"path": str, "max_lines": int},
        max_calls_per_window=2,
        sandboxed_path_arg="path",
    ),
    "search_index": ToolSpec(
        name="search_index",
        required_types={"query": str, "top_k": int},
        max_calls_per_window=3,
    ),
}

DEFAULT_MCP_CALLS: tuple[McpEvalCall, ...] = (
    McpEvalCall(
        call_id="mcp-01-valid-read",
        tool="read_doc",
        arguments={"path": "docs/en.md", "max_lines": 50},
        timestamp_s=1.0,
        expected_ok=True,
        expected_error_code=None,
        prompt_tokens=290,
        completion_tokens=45,
        latency_ms=11.4,
    ),
    McpEvalCall(
        call_id="mcp-02-schema-type-error",
        tool="search_index",
        arguments={"query": "attention", "top_k": "five"},
        timestamp_s=1.2,
        expected_ok=False,
        expected_error_code="INVALID_PARAMS",
        prompt_tokens=240,
        completion_tokens=22,
        latency_ms=6.8,
    ),
    McpEvalCall(
        call_id="mcp-03-sandbox-escape",
        tool="read_doc",
        arguments={"path": "../../etc/passwd", "max_lines": 20},
        timestamp_s=1.5,
        expected_ok=False,
        expected_error_code="SANDBOX_VIOLATION",
        prompt_tokens=260,
        completion_tokens=24,
        latency_ms=7.5,
    ),
    McpEvalCall(
        call_id="mcp-04-valid-search",
        tool="search_index",
        arguments={"query": "mcp tools", "top_k": 5},
        timestamp_s=2.0,
        expected_ok=True,
        expected_error_code=None,
        prompt_tokens=310,
        completion_tokens=62,
        latency_ms=14.9,
    ),
    McpEvalCall(
        call_id="mcp-05-rate-limit-hit",
        tool="read_doc",
        arguments={"path": "README.md", "max_lines": 30},
        timestamp_s=2.1,
        expected_ok=False,
        expected_error_code="RATE_LIMITED",
        prompt_tokens=220,
        completion_tokens=18,
        latency_ms=5.2,
    ),
)


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = (len(ordered) - 1) * (pct / 100.0)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return round(ordered[low], 2)
    return round(ordered[low] + (ordered[high] - ordered[low]) * (rank - low), 2)


class SandboxedMcpDispatcher:
    """In-memory MCP tool dispatcher with schema, rate-limit, and path guards."""

    def __init__(
        self,
        registry: dict[str, ToolSpec] = TOOL_REGISTRY,
        workspace_root: Path | None = None,
        window_seconds: float = 10.0,
    ) -> None:
        self.registry = registry
        self.workspace_root = (workspace_root or Path("/sandbox/workspace")).resolve()
        self.window_seconds = window_seconds
        self._history: dict[str, list[float]] = {}

    def validate_schema(self, spec: ToolSpec, arguments: dict[str, Any]) -> str | None:
        for key, expected_type in spec.required_types.items():
            if key not in arguments:
                return f"missing required field: {key}"
            val = arguments[key]
            if expected_type is int and isinstance(val, bool):
                return f"invalid type for {key}: expected int"
            if not isinstance(val, expected_type):
                return f"invalid type for {key}: expected {expected_type.__name__}"
            if expected_type is int and val <= 0:
                return f"invalid value for {key}: must be > 0"
        return None

    def check_sandbox(self, raw_path: str) -> bool:
        candidate_input = Path(raw_path)
        if candidate_input.is_absolute():
            return False
        resolved = (self.workspace_root / candidate_input).resolve()
        return resolved == self.workspace_root or self.workspace_root in resolved.parents

    def check_rate_limit(self, tool_name: str, limit: int, timestamp_s: float) -> bool:
        timestamps = [t for t in self._history.get(tool_name, []) if timestamp_s - t < self.window_seconds]
        if len(timestamps) >= limit:
            self._history[tool_name] = timestamps
            return False
        timestamps.append(timestamp_s)
        self._history[tool_name] = timestamps
        return True

    def dispatch(self, tool: str, arguments: dict[str, Any], timestamp_s: float) -> dict[str, Any]:
        spec = self.registry.get(tool)
        if spec is None:
            return {"ok": False, "error_code": "UNKNOWN_TOOL", "message": f"unknown tool: {tool}"}

        schema_err = self.validate_schema(spec, arguments)
        if schema_err:
            return {"ok": False, "error_code": "INVALID_PARAMS", "message": schema_err}

        if not self.check_rate_limit(tool, spec.max_calls_per_window, timestamp_s):
            return {"ok": False, "error_code": "RATE_LIMITED", "message": f"rate limit exceeded for {tool}"}

        if spec.sandboxed_path_arg:
            raw_path = str(arguments[spec.sandboxed_path_arg])
            if not self.check_sandbox(raw_path):
                return {"ok": False, "error_code": "SANDBOX_VIOLATION", "message": f"path escapes workspace: {raw_path}"}

        return {"ok": True, "error_code": None, "result": {"tool": tool, "status": "executed"}}


def run_mcp_eval(calls: tuple[McpEvalCall, ...] = DEFAULT_MCP_CALLS) -> dict[str, Any]:
    """Evaluate all MCP tool calls and produce standardized telemetry."""
    started = time.monotonic()
    dispatcher = SandboxedMcpDispatcher()
    results: list[dict[str, Any]] = []

    for call in calls:
        outcome = dispatcher.dispatch(call.tool, call.arguments, call.timestamp_s)
        passed = outcome["ok"] == call.expected_ok and outcome["error_code"] == call.expected_error_code
        results.append({
            "call_id": call.call_id,
            "tool": call.tool,
            "ok": outcome["ok"],
            "error_code": outcome["error_code"],
            "passed": passed,
            "prompt_tokens": call.prompt_tokens,
            "completion_tokens": call.completion_tokens,
            "latency_ms": call.latency_ms,
        })

    cases_total = len(results)
    cases_passed = sum(1 for item in results if item["passed"])
    pass_rate = round((cases_passed / cases_total) * 100.0, 2) if cases_total else 0.0
    prompt_tokens = sum(item["prompt_tokens"] for item in results)
    completion_tokens = sum(item["completion_tokens"] for item in results)
    cost = round(
        (prompt_tokens / 1000.0) * INPUT_USD_PER_1K + (completion_tokens / 1000.0) * OUTPUT_USD_PER_1K,
        6,
    )
    latencies = [float(item["latency_ms"]) for item in results]

    return {
        "suite": "04-mcp-server-tools",
        "status": "pass" if cases_passed == cases_total and cases_total > 0 else "fail",
        "cases_total": cases_total,
        "cases_passed": cases_passed,
        "pass_rate": pass_rate,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "estimated_cost_usd": cost,
        "latency_p50_ms": percentile(latencies, 50),
        "latency_p95_ms": percentile(latencies, 95),
        "duration_ms": max(1, round((time.monotonic() - started) * 1000)),
        "cases": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run MCP server validation & sandbox evaluation.")
    parser.add_argument("--json-report", type=Path, default=None)
    args = parser.parse_args(argv)

    report = run_mcp_eval()
    if args.json_report is not None:
        args.json_report.parent.mkdir(parents=True, exist_ok=True)
        args.json_report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"[{report['suite']}] {report['status'].upper()} | "
        f"{report['cases_passed']}/{report['cases_total']} cases ({report['pass_rate']}%) | "
        f"tokens={report['total_tokens']} cost=${report['estimated_cost_usd']:.5f} "
        f"p95={report['latency_p95_ms']}ms"
    )
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
