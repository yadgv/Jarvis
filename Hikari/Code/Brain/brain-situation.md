---
type: code
tags: [code, brain]
summary: "'Right now' line in the prompt: next event today, weather, timers (cached, never blocks)"
updated: 2026-12-16
path: brain/situation.py
area: brain
aliases: [situation.py]
---
# brain/situation.py

`prompt_line()` adds one line to [[brain-llm]]'s system prompt: next timed event today (or 'now: X until ...') from [[skills-calendar_events]], weather now + today from [[skills-weather]], running timers. Calendar cached 10 min, weather 30 min, refreshed in a background thread (first turn has none). Model told to use it only when it helps. Off: `SITUATION_CONTEXT = False`. Tests: tests/test_smarter_wave2.py.

Part of [[Brain MOC]]

- Dec 16: calendar events come back naive (local); `next_event` makes both sides naive, so the next-event line works again (it failed every read on Dec 15).
