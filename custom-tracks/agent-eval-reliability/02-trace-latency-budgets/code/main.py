"""Trace span analyzer and latency/cost budget enforcer.

Reference: custom-tracks/agent-eval-reliability/02-trace-latency-budgets/docs/en.md
Evaluates multi-step agent traces against latency p95 and token/cost budgets.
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
class TraceSpan:
    trace_id: str
    kind: str  # "llm" | "tool" | "wait"
    duration_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0


SAMPLE_SPANS: tuple[TraceSpan, ...] = (
    TraceSpan("tr-001", "llm", 42.0, prompt_tokens=510, completion_tokens=110),
    TraceSpan("tr-001", "tool", 18.5),
    TraceSpan("tr-001", "llm", 36.5, prompt_tokens=620, completion_tokens=145),
    TraceSpan("tr-002", "llm", 55.0, prompt_tokens=480, completion_tokens=98),
    TraceSpan("tr-002", "tool", 22.0),
    TraceSpan("tr-003", "llm", 48.0, prompt_tokens=540, completion_tokens=132),
    TraceSpan("tr-003", "wait", 12.0),
    TraceSpan("tr-004", "llm", 61.0, prompt_tokens=590, completion_tokens=150),
    TraceSpan("tr-004", "tool", 19.0),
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


def aggregate_traces(
    spans: tuple[TraceSpan, ...] = SAMPLE_SPANS,
    max_trace_ms: float = 150.0,
    max_trace_cost_usd: float = 0.02,
) -> dict[str, Any]:
    """Group spans by trace_id and evaluate latency & cost budgets."""
    started = time.monotonic()
    grouped: dict[str, dict[str, Any]] = {}

    for span in spans:
        entry = grouped.setdefault(
            span.trace_id,
            {
                "trace_id": span.trace_id,
                "llm_ms": 0.0,
                "tool_ms": 0.0,
                "wait_ms": 0.0,
                "total_ms": 0.0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
            },
        )
        entry["total_ms"] += span.duration_ms
        if span.kind == "llm":
            entry["llm_ms"] += span.duration_ms
        elif span.kind == "tool":
            entry["tool_ms"] += span.duration_ms
        else:
            entry["wait_ms"] += span.duration_ms
        entry["prompt_tokens"] += span.prompt_tokens
        entry["completion_tokens"] += span.completion_tokens

    trace_reports = []
    for trace_id in sorted(grouped):
        item = grouped[trace_id]
        cost = round(
            (item["prompt_tokens"] / 1000.0) * INPUT_USD_PER_1K
            + (item["completion_tokens"] / 1000.0) * OUTPUT_USD_PER_1K,
            6,
        )
        within_latency = item["total_ms"] <= max_trace_ms
        within_cost = cost <= max_trace_cost_usd
        trace_reports.append({
            **item,
            "total_ms": round(item["total_ms"], 2),
            "estimated_cost_usd": cost,
            "within_budget": within_latency and within_cost,
        })

    cases_total = len(trace_reports)
    cases_passed = sum(1 for item in trace_reports if item["within_budget"])
    pass_rate = round((cases_passed / cases_total) * 100.0, 2) if cases_total else 0.0
    prompt_tokens = sum(item["prompt_tokens"] for item in trace_reports)
    completion_tokens = sum(item["completion_tokens"] for item in trace_reports)
    total_cost = round(sum(item["estimated_cost_usd"] for item in trace_reports), 6)
    totals = [float(item["total_ms"]) for item in trace_reports]

    return {
        "suite": "02-trace-latency-budgets",
        "status": "pass" if cases_passed == cases_total and cases_total > 0 else "fail",
        "cases_total": cases_total,
        "cases_passed": cases_passed,
        "pass_rate": pass_rate,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "estimated_cost_usd": total_cost,
        "latency_p50_ms": percentile(totals, 50),
        "latency_p95_ms": percentile(totals, 95),
        "duration_ms": max(1, round((time.monotonic() - started) * 1000)),
        "traces": trace_reports,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze trace spans and enforce latency/cost budgets.")
    parser.add_argument("--max-trace-ms", type=float, default=150.0)
    parser.add_argument("--max-trace-cost-usd", type=float, default=0.02)
    parser.add_argument("--json-report", type=Path, default=None)
    args = parser.parse_args(argv)

    report = aggregate_traces(
        max_trace_ms=args.max_trace_ms,
        max_trace_cost_usd=args.max_trace_cost_usd,
    )
    if args.json_report is not None:
        args.json_report.parent.mkdir(parents=True, exist_ok=True)
        args.json_report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"[{report['suite']}] {report['status'].upper()} | "
        f"{report['cases_passed']}/{report['cases_total']} traces within budget | "
        f"tokens={report['total_tokens']} cost=${report['estimated_cost_usd']:.5f} "
        f"p50={report['latency_p50_ms']}ms p95={report['latency_p95_ms']}ms"
    )
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
