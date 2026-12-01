---
type: code
area: root
path: ui_events.py
summary: "A tiny bridge between the voice loop and any window (gui.py)"
aliases: [ui_events.py]
tags: [code, root]
updated: 2026-12-01
---
# ui_events.py

A tiny bridge between the voice loop and any window (gui.py).

## Docstring (more)
The voice loop calls emit() when something happens; a window subscribes with
on(). The window sends things back through `inbox` (typed messages, the Talk
button) and `stop_speaking` (the Stop button). With no window open, nothing
listens and everything works exactly as before.

## Public names
- `on`
- `emit`
- `task`
- `task_done`
- `click_at`
- `poll`
- `already_running`

## Tests
`tests/test_ui_events.py`

## Lines
79

Part of [[PC Hikari]]
