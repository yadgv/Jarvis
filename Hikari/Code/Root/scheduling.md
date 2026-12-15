---
type: code
area: root
path: scheduling.py
summary: "Sensible times + travel time for anything Hikari puts on the calendar (PC and hub)"
aliases: [scheduling.py]
tags: [code, root, skills, hub]
updated: 2026-12-15
---
# scheduling.py

Shared by [[skills-icloud_calendar]] (PC) and [[hub-hub_tasks]] / [[hub-autonomy]] (hub). Python 3.8, stdlib + `requests`.

- **Places** (.env "Your places", sent to the hub by [[room_hub]]): `HOME_ADDRESS` (blank = HOME_CITY), `SCHOOL_ADDRESS`, `WORK_ADDRESS`, `PLACES=Gym=...; Grandma=...`. `place_of(title, where)` finds an event's place from its location, else a place name or alias in the title (lecture/lab/exam → school, shift → work). Online/zoom links = no place.
- **Travel**: `travel_minutes(a, b)` geocodes with OpenStreetMap Nominatim and routes with the free OSRM demo server (x1.2 traffic + 4 min, rounded up to 5; transit x1.8), straight-line guess if routing fails, unknown address = 0. Cached in `places_cache.json` (PC memory/, hub `~/.jarvis-hub/`). `TRAVEL_MODE` driving/transit/cycling/walking.
- **Times**: `day_window()` = `SCHEDULE_HOURS` (weekdays 08:00-22:00) / `SCHEDULE_WEEKEND_HOURS` (10:00-22:00); `sensible()` says why a time isn't. `find_slot()` = first start (15-min steps) with `SCHEDULE_BUFFER_MIN` (10) around events, prayer blocks (15 min, `SCHEDULE_PRAYERS=1`), and travel from the previous event's place (or home) and to the next one.
- `plan_trip(start, place, events)` → minutes, from where, leave-by time, and the event he'd have to leave early.
- `TRAVEL_BLOCKS=0` = no "Travel to X" events (still says when to leave).

Tests: `tests/test_scheduling.py`.
