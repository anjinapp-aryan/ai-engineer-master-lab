# Deterministic Agent Evals & Regression Gates

> Build repeatable, offline-first golden test harnesses before trusting non-deterministic LLM outputs in production.

**Type:** Build
**Languages:** Python
**Prerequisites:** None
**Time:** ~60 minutes

## Learning Objectives
- Define deterministic golden evaluation fixtures with exact, subset, and regex matchers
- Compute weighted rubric pass rates and fail-fast regression thresholds
- Track per-case prompt/completion token counts and estimated USD cost
- Emit machine-readable JSON evaluation reports for CI and telemetry pipelines

## Architecture

```mermaid
flowchart LR
    A["Golden Fixtures (Input + Expected)"] --> B["Deterministic Evaluator"]
    B --> C["Exact / JSON-Key / Regex Matchers"]
    C --> D["Pass Rate & Token/Cost Aggregator"]
    D --> E["Regression Gate (Exit 0 / 1) + JSON Report"]
```

## Build It

Run the deterministic regression evaluator and its unit tests:

```bash
python custom-tracks/agent-eval-reliability/01-deterministic-evals/code/main.py
python -m unittest discover -s custom-tracks/agent-eval-reliability/01-deterministic-evals/code/tests -v
```

## Shipped Artifact

- [`outputs/eval-gate-template.json`](../outputs/eval-gate-template.json): Reusable CI regression gate policy template.
