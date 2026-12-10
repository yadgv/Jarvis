---
type: code
area: skills
path: skills/calendar_events.py
summary: "Read your calendar from a private iCal link (read-only, no sign-in setup)"
aliases: [calendar_events.py]
tags: [code, skills]
updated: 2026-12-10
---
# skills/calendar_events.py

Read your calendar from a private iCal link (read-only, no sign-in setup).

## Docstring (more)
Google Calendar: Settings > (your calendar) > Integrate calendar >
"Secret address in iCal format". Put it in .env as
    CALENDAR_ICS_URLS=https://calendar.google.com/calendar/ical/.../basic.ics
Several calendars: separate the links with spaces. Outlook and iCloud
calendars have the same kind of link (webcal:// links work too).

## Public names
- `find_free_time`, `events_between`, `free_slots` (Dec 10, Muse parity: event planning)
- `get_events`

## Uses
`skills`

## Lines
153

Part of [[Skills]]
