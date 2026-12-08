---
type: code
area: hub
path: hub/proactive.py
summary: "Speaking up first: nudge delivery rules, why log ('why did you do that?'), evening preview, leave-now, study nudges, nightly digest"
aliases: [proactive.py]
tags: [code, hub, proactive]
updated: 2026-12-08
---
# hub/proactive.py

Hikari acting before he's asked (ziad, Dec 8). No model calls; free Open-Meteo + OpenStreetMap only.

- `Nudger`: every proactive line goes through it. Speaker via `Hub._remind` (held by the desk sensor while he's out of the room), Telegram when the phone says he's out. One per key per day, max `HUB_NUDGES_PER_HOUR` (3) spoken (rest to Telegram), silent in `HUB_NUDGE_QUIET` (23-8) unless urgent. "Stop nudging me" (until morning), "be quiet for an hour", "nudges back on". `here_only` nudges (health) are dropped while he's out. State `~/.jarvis-hub/nudges.json`.
- `WhyLog` (`why.jsonl`): one line per thing done/said on its own + reason. "Why did you do that / why did the light turn off" answers the newest match. Desk-sensor light changes are logged via `Hub._desk_log`. Digest of the day to Telegram at `HUB_DIGEST` (21:30).
- `Planner` (thread `proactive`, every minute, events cached 10 min from `week_events`, which now also gives `where` and `canvas`):
  - leave-now: event with a real place → Nominatim + OSRM drive time (+20%, cached in `travel_cache.json`), nudge at start − drive − `HUB_LEAVE_BUFFER` (10) − 10 snow / 5 rain. Urgent (ignores quiet/mute).
  - heads-up `HUB_EVENT_HEADSUP` (10, 0 = off) min before other timed events.
  - evening preview at `HUB_EVENING` (21:00): tomorrow's first events, bedtime for 8 h sleep, Canvas/deadline items, weather.
  - study at `HUB_STUDY_HOUR` (16): Canvas/deadline events due within 2 days, once a day each.
- `Health` (desk sensor only): stand up after `HUB_STAND_MIN` (50) sitting, water every `HUB_WATER_MIN` (120) in the room 10-21, "it's late" once at `HUB_LATE_HOUR` (1 AM) at the desk. Dropped while he's out.
- `Hub._phone_moved`: phone says he left → light + music off; home after dark → light on (`HUB_AWAY_LIGHTS=0` off). Why-logged.

Tests: `tests/test_hub_proactive.py`, `tests/test_hub_routines.py`. Wired in [[hub-nano_hub]]. Part of [[Room hub]].
