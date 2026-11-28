# Trace Span & Latency Budget Enforcement

> Measure where agent loops spend wall-clock time and token budget before scaling tool calls.

**Type:** Build
**Languages:** Python
**Prerequisites:** 01-deterministic-evals
**Time:** ~75 minutes

## Learning Objectives
- Parse hierarchical trace spans into model inference, tool execution, and wait phases
- Compute p50 and p95 latency metrics and detect SLA budget violations
- Aggregate per-trace prompt/completion token counts and USD spend against ceiling limits
- Export budget compliance telemetry for run-over-run regression diffing

## Architecture

```mermaid
flowchart TD
    A["Trace Spans (LLM + Tool + Wait)"] --> B["Span Aggregator"]
    B --> C["p50 / p95 Latency Calculator"]
    B --> D["Token & Cost Ceiling Checker"]
    C --> E["Budget Compliance Report (JSON)"]
    D --> E
```

## Build It

Run the trace latency & token budget evaluator and its unit tests:

```bash
python custom-tracks/agent-eval-reliability/02-trace-latency-budgets/code/main.py
python -m unittest discover -s custom-tracks/agent-eval-reliability/02-trace-latency-budgets/code/tests -v
```

## Shipped Artifact

- [`outputs/budget-policy-template.json`](../outputs/budget-policy-template.json): Reusable trace latency and token cost budget policy.
