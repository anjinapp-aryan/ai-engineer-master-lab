# MCP Server Tool Validation, Rate Limiting & Sandboxing

> Enforce strict input schemas, per-tool rate limits, and workspace path boundaries before exposing any MCP tool to an agent.

**Type:** Build
**Languages:** Python
**Prerequisites:** 01-deterministic-evals, 02-trace-latency-budgets, 03-guardrail-failure-eval
**Time:** ~75 minutes

## Learning Objectives
- Define typed MCP tool schemas and reject malformed or missing arguments deterministically
- Implement per-tool token-bucket / sliding-window rate limiting across burst calls
- Confine filesystem tool arguments strictly inside a sandboxed workspace root
- Evaluate MCP server safety and latency compliance with structured JSON telemetry

## Architecture

```mermaid
flowchart LR
    A["MCP JSON-RPC Request"] --> B["Schema Validator"]
    B --> C["Rate Limiter (Per-Tool Window)"]
    C --> D["Workspace Sandbox Guard"]
    D --> E["Tool Handler + Telemetry Report"]
```

## Build It

Run the MCP server tool harness and its unit tests:

```bash
python custom-tracks/agent-eval-reliability/04-mcp-server-tools/code/main.py
python -m unittest discover -s custom-tracks/agent-eval-reliability/04-mcp-server-tools/code/tests -v
```

## Shipped Artifact

- [`outputs/mcp-tool-policy-template.json`](../outputs/mcp-tool-policy-template.json): Reusable MCP schema, rate-limit, and sandbox policy template.
