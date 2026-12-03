---
type: reference
tags: [testing, ci]
summary: "How to test Hikari: pytest, test bench, talk tests, CI"
updated: 2026-12-03
---
# Testing

- `pytest` : unit tests in `tests/` (~100 files, no mic or key needed). Run one: `pytest tests/test_govee.py -q`
- `python run_tests.py --offline` : test bench of real questions ([[run_tests]], `testbench/`)
- `python talk_tests.py` : Hikari talks to an AI playing ziad, graded ([[talk_tests]])
- Hub: py3.8 compile of `hub/*.py updater.py govee.py` + shellcheck (CI)
- CI: see [[CI and updates]]. PRs auto-merge when green.
- `tests/conftest.py` points `config.MEMORY_DIR` at a temp folder (set at import, then a fresh one per test via `private_memory`), so tests never touch the real `memory/` (history, settings, keys).
- Log-driven fixes get a `tests/test_log_<date>.py` file.
