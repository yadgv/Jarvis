---
type: code
area: skills
path: skills/briefing.py
summary: "Morning briefing: weather, today's calendar, reminders and a few headlines"
aliases: [briefing.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/briefing.py

Morning briefing: weather, today's calendar, reminders and a few headlines.

## Docstring (more)
Hikari gives it on your first hello of the day ("good morning", "hey Hikari,
hi"...), and any time you ask for it ("brief me", "what's my day look like").

## Public names
- `daily_briefing`
- `mark_briefed`
- `is_first_hello`

## Uses
`brain`, `skills`

## Tests
`tests/test_briefing.py`

## Lines
87

## Weekly review (Dec 15)
`weekly_review`: next 7 days of calendar, Canvas due this week, reminders, goals, 7-day weather, flashcards; model gives a short week plan + 1-2 suggestions and offers to add them. 'plan my week' / 'how's my week looking' (`WEEK`) runs it directly via `skills.route`.

Part of [[Skills]]
