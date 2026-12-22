---
type: code
area: skills
path: skills/timers.py
summary: "Timers and alarms; a new timer says its exact end time"
aliases: [timers.py]
tags: [code, skills]
updated: 2026-12-22
---
# skills/timers.py

Timers and alarms. When one goes off, Hikari says so out loud.

## Docstring (more)
main.py sets `announce` to a function that speaks a message; until then
finished timers are just printed.

Running ones are saved in `memory/timers.json`; `restore()` (main.py at start) sets them again after a restart (Dec 22).

Setting a timer replies with its exact end time ("It ends at 3:05 PM."); `list_timers` gives each one's end time too.

## Public names
- `set_timer`
- `set_alarm`
- `list_timers`
- `cancel_timer`

## Lines
135

Part of [[Skills]]
