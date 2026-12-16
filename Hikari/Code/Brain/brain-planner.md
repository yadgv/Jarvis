---
type: code
tags: [code, brain]
summary: "Several jobs in one request: split into steps, model told to do all, +3 tool rounds"
updated: 2026-12-16
path: brain/planner.py
area: brain
aliases: [planner.py]
---
# brain/planner.py

`steps()` splits on commas/and/then/also only before a command verb (so 'rock and roll' or 'call mom and buy milk' stay whole). [[brain-llm]] adds `note()` listing the steps and sets `_extra_rounds` (EXTRA_ROUNDS=3) for that turn; skips quick/no-model and local paths. Logs `[planner]`. No model call. Wave 4: after remind/text/message/email/tell/ask the next "and ..." part stays with it unless it starts with a device verb (open/play/set/turn...). If every step is a quick command ([[brain-offline]]), [[brain-llm]] `_quick_steps_turn` runs them all with no model; if one needs words, the model gets only the rest. Tests: tests/test_smarter_wave2.py, tests/test_smarter_wave4.py.

Part of [[Brain MOC]]
