"""Deterministic agent evaluation harness and regression gate.

Reference: custom-tracks/agent-eval-reliability/01-deterministic-evals/docs/en.md
Evaluates golden agent outputs using exact, JSON-schema key, and regex matchers
while tracking token usage, estimated USD cost, and percentile latency.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import re
import time
from typing import Any


INPUT_USD_PER_1K = 0.0015
OUTPUT_USD_PER_1K = 0.0060


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    matcher: str
    expected: Any
    actual: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float


GOLDEN_CASES: tuple[EvalCase, ...] = (
    EvalCase(
        case_id="tool-route-search",
        matcher="json_subset",
        expected={"tool": "search_docs", "top_k": 5},
        actual='{"tool": "search_docs", "top_k": 5, "trace_id": "tr-101"}',
        prompt_tokens=310,
        completion_tokens=48,
        latency_ms=14.2,
    ),
    EvalCase(
        case_id="citation-format",
        matcher="regex",
        expected=r"\[source:\s*phases/\d{2}-[a-z0-9-]+/\d{2}-[a-z0-9-]+\]",
        actual="Answer grounded in [source: phases/05-nlp/03-tokenizers].",
        prompt_tokens=420,
        completion_tokens=92,
        latency_ms=21.5,
    ),
    EvalCase(
        case_id="exact-status-code",
        matcher="exact",
        expected="OK_READY",
        actual="OK_READY",
        prompt_tokens=180,
        completion_tokens=12,
        latency_ms=9.8,
    ),
    EvalCase(
        case_id="budget-clamp-check",
        matcher="json_subset",
        expected={"approved": False, "reason": "budget_exceeded"},
        actual='{"approved": false, "reason": "budget_exceeded", "remaining": 0}',
        prompt_tokens=295,
        completion_tokens=56,
        latency_ms=18.7,
    ),
    EvalCase(
        case_id="sql-readonly-guard",
        matcher="regex",
        expected=r"^SELECT\s+.+\s+FROM\s+\w+\s+LIMIT\s+\d+;?$",
        actual="SELECT id, title FROM lessons LIMIT 10;",
        prompt_tokens=260,
        completion_tokens=41,
        latency_ms=16.0,
    ),
    EvalCase(
        case_id="structured-handoff",
        matcher="json_subset",
        expected={"handoff": "escalate", "priority": "high"},
        actual='{"handoff": "escalate", "priority": "high", "owner": "oncall"}',
        prompt_tokens=355,
        completion_tokens=64,
        latency_ms=28.4,
    ),
)


def percentile(values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile for a non-empty float list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = (len(ordered) - 1) * (pct / 100.0)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return round(ordered[low], 2)
    frac = rank - low
    return round(ordered[low] + (ordered[high] - ordered[low]) * frac, 2)


def estimate_cost_usd(prompt_tokens: int, completion_tokens: int) -> float:
    """Calculate estimated USD cost from token counts."""
    cost = (prompt_tokens / 1000.0) * INPUT_USD_PER_1K + (completion_tokens / 1000.0) * OUTPUT_USD_PER_1K
    return round(cost, 6)


def evaluate_case(case: EvalCase) -> dict[str, Any]:
    """Run deterministic matcher on one EvalCase."""
    passed = False
    reason = ""
    if case.matcher == "exact":
        passed = case.actual.strip() == str(case.expected).strip()
        if not passed:
            reason = f"expected {case.expected!r}, got {case.actual!r}"
    elif case.matcher == "regex":
        passed = re.search(str(case.expected), case.actual) is not None
        if not passed:
            reason = f"pattern {case.expected!r} did not match"
    elif case.matcher == "json_subset":
        try:
            parsed = json.loads(case.actual)
            if not isinstance(parsed, dict) or not isinstance(case.expected, dict):
                reason = "json_subset requires dict objects"
            else:
                missing = {k: v for k, v in case.expected.items() if parsed.get(k) != v}
                passed = not missing
                if missing:
                    reason = f"mismatched keys: {missing}"
        except json.JSONDecodeError as exc:
            reason = f"invalid json: {exc}"
    else:
        reason = f"unknown matcher: {case.matcher}"

    return {
        **asdict(case),
        "passed": passed,
        "reason": reason,
        "estimated_cost_usd": estimate_cost_usd(case.prompt_tokens, case.completion_tokens),
    }


def run_suite(cases: tuple[EvalCase, ...] = GOLDEN_CASES, min_pass_rate: float = 100.0) -> dict[str, Any]:
    """Evaluate all golden cases and return a structured telemetry report."""
    started = time.monotonic()
    results = [evaluate_case(case) for case in cases]
    cases_passed = sum(1 for item in results if item["passed"])
    cases_total = len(results)
    pass_rate = round((cases_passed / cases_total) * 100.0, 2) if cases_total else 0.0

    prompt_tokens = sum(item["prompt_tokens"] for item in results)
    completion_tokens = sum(item["completion_tokens"] for item in results)
    latencies = [float(item["latency_ms"]) for item in results]
    duration_ms = max(1, round((time.monotonic() - started) * 1000))

    return {
        "suite": "01-deterministic-evals",
        "status": "pass" if pass_rate >= min_pass_rate else "fail",
        "min_pass_rate": min_pass_rate,
        "cases_total": cases_total,
        "cases_passed": cases_passed,
        "pass_rate": pass_rate,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "estimated_cost_usd": estimate_cost_usd(prompt_tokens, completion_tokens),
        "latency_p50_ms": percentile(latencies, 50),
        "latency_p95_ms": percentile(latencies, 95),
        "duration_ms": duration_ms,
        "cases": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run deterministic agent eval suite.")
    parser.add_argument("--min-pass-rate", type=float, default=100.0)
    parser.add_argument("--json-report", type=Path, default=None)
    args = parser.parse_args(argv)

    report = run_suite(min_pass_rate=args.min_pass_rate)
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
