---
type: code
area: root
path: run_tests.py
summary: "Ask Hikari a list of real questions and see how he does"
aliases: [run_tests.py]
tags: [code, root]
updated: 2026-12-01
---
# run_tests.py

Ask Hikari a list of real questions and see how he does.

## Docstring (more)
python3.13 run_tests.py              live: the free AI models answer (never Claude)
    python3.13 run_tests.py --offline    no AI: only the routing he decides himself
    python3.13 run_tests.py --only brief --delay 8

Nothing really happens on the PC: every tool is a dry run (written down, not
done). The conversations are in testbench/cases.py. A report goes to
testbench/reports/ (Markdown to read, JSON to compare runs).

## Public names
- `as_list`
- `conversation_checks`
- `setup_case`
- `check_offline`
- `rest_wait`
- `check_live`
- `go_live`
- `run`
- `report`
- `main_cli`

## Uses
`brain`, `skills`

## Lines
267

Part of [[PC Hikari]]
