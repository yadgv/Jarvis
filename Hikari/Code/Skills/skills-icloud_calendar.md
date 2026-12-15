---
type: code
area: skills
path: skills/icloud_calendar.py
summary: "Add, move and delete events in your iCloud calendar (CalDAV)"
aliases: [icloud_calendar.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/icloud_calendar.py

Add events to your iCloud calendar (CalDAV).

## Docstring (more)
Reading the calendar uses the public iCal link (calendar_events.py); adding
needs a sign-in. Apple doesn't let apps use your real password, so make an
app-specific password:
  appleid.apple.com > Sign-In and Security > App-Specific Passwords > +
and put these in .env:
  ICLOUD_USERNAME=you@icloud.com          (your Apple ID email)
  ICLOUD_APP_PASSWORD=abcd-efgh-ijkl-mnop
  ICLOUD_CALENDAR=Home                    (optional: default calendar for new events)
With these set, reading the calendar also uses iCloud, so every calendar
(one per class, work, ...) is seen, not just the one in the iCal link.

## Public names
- `list_calendars`
- `find_calendar`
- `read_events`
- `build_ics`
- `add_event`
- `delete_event`

## Uses
`skills`

## Tests
`tests/test_icloud_calendar.py`

## Lines
362

Part of [[Skills]]

Dec 9: `move_calendar_event` (title + current date + new_start): keeps the length, bumps SEQUENCE, PUT with If-Match. Skips repeating events and events with invitees (move those in the Calendar app so invitees are told).

Dec 15: `add_calendar_event` no longer needs a yes. `find_time` (date only) picks a sensible slot ([[scheduling]]); a timed start in the night without `exact_time` is moved to a sensible slot that day; `earliest`/`latest` narrow it. A place (location or saved name) gets a "Travel to X" event before it and "Leave by ..." in the reply.
