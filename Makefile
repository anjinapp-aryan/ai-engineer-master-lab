.PHONY: help test test-strict test-all sync benchmark

ifeq ($(OS),Windows_NT)
PYTHON := python
BASH := "C:/Program Files/Git/bin/bash.exe"
else
PYTHON := python3
BASH := bash
endif

SUITE ?= baseline

help:
	@echo Available targets:
	@echo   make test         - Run baseline audits and project suite via scripts/run_telemetry.py
	@echo   make test-strict  - Run strict verification across all configured stages (no skips allowed)
	@echo   make test-all     - Run full 79-project sweep (requires go, rustc, and POSIX on Linux/WSL)
	@echo   make sync         - Sync local branch with upstream/main via scripts/sync_upstream.sh
	@echo   make benchmark    - Run verification suite and write JSON telemetry to learning-artifacts/runs/

test:
	$(PYTHON) scripts/run_telemetry.py --mode test --suite $(SUITE)

test-strict:
	$(PYTHON) scripts/run_telemetry.py --mode strict --suite $(SUITE) --strict

test-all:
	$(PYTHON) scripts/run_telemetry.py --mode test --suite all

sync:
	$(BASH) ./scripts/sync_upstream.sh

benchmark:
	$(PYTHON) scripts/run_telemetry.py --mode benchmark --suite $(SUITE)
