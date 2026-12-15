---
type: code
area: skills
path: skills/screen_time.py
summary: "Screen time per app/site on the PC, daily limits as a spoken heads-up (never blocks)"
aliases: [screen_time.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/screen_time.py

"How long was I on YouTube today?", "my screen time this week", "limit YouTube to an hour a day".

Every 30 s the window in front is counted (skipped when idle > SCREEN_TIME_IDLE_MIN). Only a label is kept: a known site from the title (YouTube, Canvas, ChatGPT...) or the app's friendly name, never the title. Saved every 5 min to memory/screen_time.json (30 days). A limit gives one spoken heads-up a day. Weekly review shows the week's total + top 3. Windows only. Config: SCREEN_TIME, SCREEN_TIME_IDLE_MIN.

Also `remind_on_open`: 'next time I open Discord, remind me to message Sam' (said once when that label is in front; kept in screen_time.json `on_open`).

## Public names
- `screen_time`, `screen_limit`, `remind_on_open` (tools)
- `label`, `add`, `totals`, `week_line`, `start`

Tests: tests/test_screen_time_school.py.

Part of [[Skills]]
