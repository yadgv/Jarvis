---
type: code
area: skills
path: skills/prayer.py
summary: "Prayer time reminders"
aliases: [prayer.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/prayer.py

Prayer time reminders. Once a week (or when the saved times run low) Hikari fetches the next 8 days of prayer times for HOME_COORDS from the free Aladhan API and saves them to memory/prayer_times.json, so reminders keep working offline. A few minutes before each prayer he says so.

## Public names
- `fetch`
- `needs_refresh`
- `check`
- `reminder_line`
- `next_prayer`
- `prompt_line`
- `start`
- `get_prayer_times`
- `set_prayer_reminders`

## Uses
`brain`, `skills`

## Tests
`tests/test_prayer.py`

## Lines
239

Part of [[Skills]]
