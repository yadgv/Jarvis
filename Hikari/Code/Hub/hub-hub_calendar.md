---
type: code
tags: [code, hub]
summary: "Calendar answers with no model: what's on a day, next event, am I free"
updated: 2026-12-22
path: hub/hub_calendar.py
area: hub
aliases: [hub_calendar.py]
---
# hub-hub_calendar

`answer(t, events)` from `nano_hub.kept_week` (a copy the planner refreshes every 10 min; reading iCloud each time took ~8 s; adding or removing an event drops it). Anything it doesn't match goes to the chat brain. Called from `Hub._quick_look` ([[hub-nano_hub]]).
