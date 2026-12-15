---
type: code
tags: [code, brain]
summary: "Several jobs in one request: split into steps, model told to do all, +3 tool rounds"
updated: 2026-12-15
path: brain/planner.py
area: brain
aliases: [planner.py]
---
# brain/planner.py

`steps()` splits on commas/and/then/also only before a command verb (so 'rock and roll' or 'call mom and buy milk' stay whole). [[brain-llm]] adds `note()` listing the steps and sets `_extra_rounds` (EXTRA_ROUNDS=3) for that turn; skips quick/no-model and local paths. Logs `[planner]`. No model call. Tests: tests/test_smarter_wave2.py.

Part of [[Brain MOC]]
