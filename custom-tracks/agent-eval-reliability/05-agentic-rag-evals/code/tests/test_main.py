"""Unit tests for 05-agentic-rag-evals."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import (
    RagEvalCase,
    evaluate_rag_case,
    main,
    run_rag_eval,
    score_answer_correctness,
    score_context_relevance,
    score_faithfulness,
)


class AgenticRagEvalTests(unittest.TestCase):
    def test_default_rag_suite_passes_all_triples(self) -> None:
        report = run_rag_eval()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["cases_passed"], 4)
        self.assertEqual(report["pass_rate"], 100.0)
        self.assertGreaterEqual(report["avg_faithfulness"], 0.7)

    def test_ungrounded_hallucination_fails_faithfulness(self) -> None:
        case = RagEvalCase(
            case_id="hallucinated",
            query="What is KV cache?",
            retrieved_chunks=("KV cache stores past key and value tensors.",),
            answer="Quantum annealing accelerates cryptocurrency mining on GPUs.",
            expected_facts=("key and value tensors",),
            prompt_tokens=200,
            completion_tokens=40,
            latency_ms=15.0,
        )
        res = evaluate_rag_case(case)
        self.assertFalse(res["passed"])
        self.assertLess(res["faithfulness"], 0.3)

    def test_irrelevant_retrieval_scores_low_relevance(self) -> None:
        rel = score_context_relevance(
            "How does Reciprocal Rank Fusion merge BM25 and vector scores?",
            ("Bananas are yellow tropical fruits.",),
        )
        self.assertEqual(rel, 0.0)

    def test_missing_expected_facts_lowers_correctness(self) -> None:
        corr = score_answer_correctness("Use vector search.", ("BM25", "Reciprocal Rank Fusion"))
        self.assertEqual(corr, 0.0)
        self.assertEqual(score_faithfulness("", ("chunk",)), 0.0)

    def test_cli_writes_json_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "rag.json"
            self.assertEqual(main(["--json-report", str(out)]), 0)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["suite"], "05-agentic-rag-evals")
            self.assertEqual(payload["cases_total"], 4)


if __name__ == "__main__":
    unittest.main()
