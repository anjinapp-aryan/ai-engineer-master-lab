# Agentic RAG Evaluation Pipelines

> Score retrieval relevance, claim-level faithfulness, and answer correctness before shipping RAG agents.

**Type:** Build (Capstone)
**Languages:** Python
**Prerequisites:** 01-deterministic-evals, 02-trace-latency-budgets, 04-mcp-server-tools
**Time:** ~90 minutes

## Learning Objectives
- Measure **context relevance** between user queries and retrieved document chunks
- Grade **faithfulness** by verifying whether answer claims are grounded in retrieved evidence
- Evaluate **answer correctness** against expected domain facts without brittle exact-string checks
- Emit aggregated RAG quality, token, cost, and p95 latency telemetry for run comparison

## Architecture

```mermaid
flowchart LR
    A["Query + Retrieved Chunks + Answer"] --> B["Context Relevance Scorer"]
    A --> C["Faithfulness Grounding Grader"]
    A --> D["Answer Correctness Fact Checker"]
    B --> E["Weighted RAG Gate + Telemetry JSON"]
    C --> E
    D --> E
```

## Build It

Run the Agentic RAG evaluation pipeline and its unit tests:

```bash
python custom-tracks/agent-eval-reliability/05-agentic-rag-evals/code/main.py
python -m unittest discover -s custom-tracks/agent-eval-reliability/05-agentic-rag-evals/code/tests -v
```

## Shipped Artifact

- [`outputs/rag-eval-rubric-template.json`](../outputs/rag-eval-rubric-template.json): Threshold policy for context relevance, faithfulness, and answer correctness.
