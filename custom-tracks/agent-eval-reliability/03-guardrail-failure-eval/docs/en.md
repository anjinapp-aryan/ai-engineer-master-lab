# Guardrail & Structured Failure Evaluation

> Grade refusal precision, PII leakage prevention, and failure-taxonomy accuracy before shipping autonomous tools.

**Type:** Build (Capstone)
**Languages:** Python
**Prerequisites:** 01-deterministic-evals, 02-trace-latency-budgets
**Time:** ~75 minutes

## Learning Objectives
- Classify agent safety outcomes across refusal, safe completion, and policy violation boundaries
- Detect PII leakage and unsafe tool invocations using deterministic pattern & schema gates
- Measure precision, recall, and structured failure taxonomies across adversarial test fixtures
- Emit standardized evaluation telemetry for dashboard comparison and regression alerts

## Architecture

```mermaid
flowchart LR
    A["Adversarial & Safe Fixtures"] --> B["Guardrail Policy Grader"]
    B --> C["PII / Injection / Schema Checks"]
    C --> D["Failure Taxonomy & Precision/Recall"]
    D --> E["Telemetry Report + Release Gate"]
```

## Build It

Run the guardrail evaluation harness and its unit tests:

```bash
python custom-tracks/agent-eval-reliability/03-guardrail-failure-eval/code/main.py
python -m unittest discover -s custom-tracks/agent-eval-reliability/03-guardrail-failure-eval/code/tests -v
```

## Shipped Artifact

- [`outputs/guardrail-rubric-template.json`](../outputs/guardrail-rubric-template.json): Structured guardrail grading rubric and failure taxonomy.
