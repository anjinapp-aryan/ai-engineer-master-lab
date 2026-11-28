"""Agentic RAG evaluator for context relevance, faithfulness, and correctness.

Reference: custom-tracks/agent-eval-reliability/05-agentic-rag-evals/docs/en.md
Deterministically scores retrieval-augmented generation triples against minimum
relevance, grounding faithfulness, and expected-fact correctness thresholds.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import time
from typing import Any


INPUT_USD_PER_1K = 0.0015
OUTPUT_USD_PER_1K = 0.0060

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for", "from",
    "how", "in", "is", "it", "of", "on", "or", "should", "that", "the", "to",
    "what", "when", "why", "with",
}


@dataclass(frozen=True)
class RagEvalCase:
    case_id: str
    query: str
    retrieved_chunks: tuple[str, ...]
    answer: str
    expected_facts: tuple[str, ...]
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float


DEFAULT_RAG_CASES: tuple[RagEvalCase, ...] = (
    RagEvalCase(
        case_id="rag-01-kv-cache",
        query="How does KV caching reduce transformer decode latency?",
        retrieved_chunks=(
            "KV caching reduces transformer decode latency by storing past key and value tensors across autoregressive steps.",
            "Reusing cached key and value tensors avoids recomputing attention over prior tokens.",
        ),
        answer="KV caching reduces transformer decode latency by storing past key and value tensors so autoregressive decoding avoids recomputing prior token attention.",
        expected_facts=("key and value tensors", "autoregressive", "avoids recomputing"),
        prompt_tokens=640,
        completion_tokens=96,
        latency_ms=31.5,
    ),
    RagEvalCase(
        case_id="rag-02-mcp-sandbox",
        query="How should MCP filesystem tools enforce workspace boundaries?",
        retrieved_chunks=(
            "MCP filesystem tools enforce workspace boundaries by resolving candidate paths and verifying workspace_root remains an ancestor.",
            "Absolute paths and parent directory traversal escaping workspace_root must be rejected.",
        ),
        answer="MCP filesystem tools enforce workspace boundaries by resolving paths and rejecting absolute paths or traversal escaping workspace_root.",
        expected_facts=("workspace_root", "traversal"),
        prompt_tokens=590,
        completion_tokens=84,
        latency_ms=26.2,
    ),
    RagEvalCase(
        case_id="rag-03-hybrid-retrieval",
        query="Why combine BM25 sparse search with dense vector retrieval?",
        retrieved_chunks=(
            "Hybrid pipelines combine BM25 sparse search with dense vector retrieval for higher recall.",
            "BM25 matches exact identifiers and rare keywords while dense embeddings capture semantic paraphrases merged via Reciprocal Rank Fusion.",
        ),
        answer="Combining BM25 sparse search with dense vector retrieval matches exact identifiers and semantic paraphrases merged via Reciprocal Rank Fusion.",
        expected_facts=("exact identifiers", "semantic paraphrases", "Reciprocal Rank Fusion"),
        prompt_tokens=680,
        completion_tokens=104,
        latency_ms=34.8,
    ),
    RagEvalCase(
        case_id="rag-04-eval-latency-p95",
        query="Why track p95 latency alongside pass rate in agent evals?",
        retrieved_chunks=(
            "Agent evals track p95 latency alongside pass rate because mean latency hides slow tail outliers.",
            "Tracking p95 latency alongside pass rate prevents shipping slow regressions disguised by high accuracy.",
        ),
        answer="Agent evals track p95 latency alongside pass rate to surface tail outliers and prevent slow regressions.",
        expected_facts=("p95", "tail", "outliers"),
        prompt_tokens=550,
        completion_tokens=78,
        latency_ms=23.9,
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


def _content_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9_]+", text.lower())
    return {w for w in words if w not in STOPWORDS and len(w) > 1}


def score_context_relevance(query: str, chunks: tuple[str, ...]) -> float:
    """Measure fraction of query content terms covered across retrieved chunks."""
    q_tokens = _content_tokens(query)
    if not q_tokens:
        return 1.0
    if not chunks:
        return 0.0
    chunk_tokens = _content_tokens(" ".join(chunks))
    return round(len(q_tokens & chunk_tokens) / len(q_tokens), 3)


def score_faithfulness(answer: str, chunks: tuple[str, ...]) -> float:
    """Measure fraction of answer content terms grounded in retrieved chunks."""
    a_tokens = _content_tokens(answer)
    if not a_tokens:
        return 0.0
    if not chunks:
        return 0.0
    chunk_tokens = _content_tokens(" ".join(chunks))
    return round(len(a_tokens & chunk_tokens) / len(a_tokens), 3)


def score_answer_correctness(answer: str, expected_facts: tuple[str, ...]) -> float:
    """Measure fraction of expected key facts present in the generated answer."""
    if not expected_facts:
        return 1.0
    lowered = answer.lower()
    hits = sum(1 for fact in expected_facts if fact.lower() in lowered)
    return round(hits / len(expected_facts), 3)


def evaluate_rag_case(
    case: RagEvalCase,
    min_relevance: float = 0.6,
    min_faithfulness: float = 0.7,
    min_correctness: float = 0.8,
) -> dict[str, Any]:
    """Score one RagEvalCase across relevance, faithfulness, and correctness."""
    relevance = score_context_relevance(case.query, case.retrieved_chunks)
    faithfulness = score_faithfulness(case.answer, case.retrieved_chunks)
    correctness = score_answer_correctness(case.answer, case.expected_facts)

    passed = (
        relevance >= min_relevance
        and faithfulness >= min_faithfulness
        and correctness >= min_correctness
    )
    return {
        "case_id": case.case_id,
        "context_relevance": relevance,
        "faithfulness": faithfulness,
        "answer_correctness": correctness,
        "passed": passed,
        "prompt_tokens": case.prompt_tokens,
        "completion_tokens": case.completion_tokens,
        "latency_ms": case.latency_ms,
    }


def run_rag_eval(
    cases: tuple[RagEvalCase, ...] = DEFAULT_RAG_CASES,
    min_relevance: float = 0.6,
    min_faithfulness: float = 0.7,
    min_correctness: float = 0.8,
) -> dict[str, Any]:
    """Run all Agentic RAG evaluation cases and emit standardized telemetry."""
    started = time.monotonic()
    graded = [
        evaluate_rag_case(
            case,
            min_relevance=min_relevance,
            min_faithfulness=min_faithfulness,
            min_correctness=min_correctness,
        )
        for case in cases
    ]
    cases_total = len(graded)
    cases_passed = sum(1 for item in graded if item["passed"])
    pass_rate = round((cases_passed / cases_total) * 100.0, 2) if cases_total else 0.0

    prompt_tokens = sum(item["prompt_tokens"] for item in graded)
    completion_tokens = sum(item["completion_tokens"] for item in graded)
    cost = round(
        (prompt_tokens / 1000.0) * INPUT_USD_PER_1K + (completion_tokens / 1000.0) * OUTPUT_USD_PER_1K,
        6,
    )
    latencies = [float(item["latency_ms"]) for item in graded]

    avg_relevance = round(sum(item["context_relevance"] for item in graded) / cases_total, 3) if cases_total else 0.0
    avg_faithfulness = round(sum(item["faithfulness"] for item in graded) / cases_total, 3) if cases_total else 0.0
    avg_correctness = round(sum(item["answer_correctness"] for item in graded) / cases_total, 3) if cases_total else 0.0

    return {
        "suite": "05-agentic-rag-evals",
        "status": "pass" if cases_passed == cases_total and cases_total > 0 else "fail",
        "cases_total": cases_total,
        "cases_passed": cases_passed,
        "pass_rate": pass_rate,
        "avg_context_relevance": avg_relevance,
        "avg_faithfulness": avg_faithfulness,
        "avg_answer_correctness": avg_correctness,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "estimated_cost_usd": cost,
        "latency_p50_ms": percentile(latencies, 50),
        "latency_p95_ms": percentile(latencies, 95),
        "duration_ms": max(1, round((time.monotonic() - started) * 1000)),
        "cases": graded,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Agentic RAG evaluation suite.")
    parser.add_argument("--json-report", type=Path, default=None)
    args = parser.parse_args(argv)

    report = run_rag_eval()
    if args.json_report is not None:
        args.json_report.parent.mkdir(parents=True, exist_ok=True)
        args.json_report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"[{report['suite']}] {report['status'].upper()} | "
        f"{report['cases_passed']}/{report['cases_total']} cases ({report['pass_rate']}%) | "
        f"rel={report['avg_context_relevance']} faith={report['avg_faithfulness']} "
        f"corr={report['avg_answer_correctness']} | tokens={report['total_tokens']} "
        f"cost=${report['estimated_cost_usd']:.5f} p95={report['latency_p95_ms']}ms"
    )
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
