---
type: code
tags: [code, hub]
summary: "List, time left, cancel one, add time and snooze for the hub's timers, alarms and reminders (no model)"
updated: 2026-12-22
path: hub/hub_timers.py
area: hub
aliases: [hub_timers.py]
---
# hub-hub_timers

`answer(t, items, ...)`, called first in `fixed_command` ([[hub-nano_hub]]). "cancel the pasta timer" drops only that one; "cancel all timers" leaves alarms and reminders alone; two matches = he asks which one. "add 5 minutes" moves the timer. "snooze" (9 min) within 15 min of one going off.
The timers themselves live in `nano_hub` (`_arm`, `_ring`, `save_timers`, `restore_timers`) and are saved in `~/.jarvis-hub/timers.json`; one that came due during a restart is said late. An alarm repeats every 30 s, 5 times, until he says anything to Hikari. Time words are in [[hub-later]].
