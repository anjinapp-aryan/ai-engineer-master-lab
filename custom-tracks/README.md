# Custom Tracks

Isolated workspace for custom lessons, domain-specific modules, and fork-only extensions.

- Upstream curriculum lives in `../phases/` and `../certifications/` and is kept clean for upstream merges.
- Place custom modules here so `scripts/audit_lessons.py` and `site/build.js` do not collide with your custom content.
- Store generated benchmarks, traces, and execution logs in `../learning-artifacts/` (gitignored).
