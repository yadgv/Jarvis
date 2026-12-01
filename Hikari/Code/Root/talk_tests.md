---
type: code
area: root
path: talk_tests.py
summary: "Hikari talks to Hikari: a second AI plays you, with a goal, and has a real back-and-forth with him"
aliases: [talk_tests.py]
tags: [code, root]
updated: 2026-12-01
---
# talk_tests.py

Hikari talks to Hikari: a second AI plays you, with a goal, and has a real back-and-forth with him. A third call grades each conversation.

## Docstring (more)
python3.13 talk_tests.py                 every scenario (free models only, never Claude)
    python3.13 talk_tests.py --only slides --delay 8

As in run_tests.py, every tool is a dry run (written down, not done). The
scenarios are in testbench/scenarios.py; the report (whole transcripts with
grades) goes to testbench/reports/.

## Public names
- `transcript_text`
- `next_line`
- `judge`
- `run_scenario`
- `skipped`
- `report`
- `run`
- `main_cli`

## Tests
`tests/test_talk_tests.py`

## Lines
212

Part of [[PC Hikari]]
