---
type: code
tags: [code, brain]
summary: "'I need to email my teacher tomorrow' -> Hikari sets the reminder himself (no asking) and says so on Telegram"
updated: 2026-12-15
path: brain/open_loops.py
area: brain
aliases: [open_loops.py]
---
# brain/open_loops.py

After each PC turn ([[brain-llm]]), `run_in_background()` checks for a to-do of his plus a time ("I need to / gotta / I'll ..." + "tomorrow / by Friday / at 6"). Skips questions, "remind me" (the tool does it) and turns that already set a reminder/event. A free model returns `{"task", "when"}` (tomorrow = 9:00, tonight = 19:00, by <day> = day before 18:00, later = +2 h); [[skills-reminders]] saves it and Telegram says what was set ("cancel that reminder" undoes). Same task within 12 h = one reminder (`memory/open_loops.json`). Off: `OPEN_LOOPS = False`. Tests: tests/test_open_loops.py.

Part of [[Brain MOC]]
