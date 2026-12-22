---
type: code
tags: [code, hub, phone]
summary: "Things at a set time with no brain: lights off at 11 / in 2 h, alarms, 'remind me at 7 to...'"
updated: 2026-12-22
path: hub/later.py
area: hub
aliases: [later.py]
---
# hub-later

`hub/later.py` (py3.8, stdlib): `clock(t, now)` reads "at 11 pm", "at 7:30", "at noon", "tomorrow at 7" (no am/pm = the next of h or h+12; "morning"/alarm/wake = am; "tonight" = pm); `strip_time`, `when(t, now, duration)`, `say_at`, `is_alarm`, `is_remind_at`.
Used by [[hub-nano_hub]]:
- `light_later` runs before any light command (in `fixed_command` and `Hub._local`): "turn the lights off in 5 hours", "lights to 30% at 9 pm", "set a timer for 1 hour to turn the lights off" schedule `govee.control` for that time. Shows in Timers as "lights off" etc. Before Dec 16 this made a plain timer and claimed the light would switch off.
- Alarms ("wake me at 7", "set an alarm for 6:45 tomorrow") and "remind me at 7:30 pm to call mom" join the in-memory `_timers` (lost on a hub restart, like timers).
- `cancel_timer(label)` + phone route `POST /timers {"cancel": label}` (the x on one timer in the app).

Dec 22: weekdays ("friday at 5"), repeats ("on weekdays", "every friday"), "remind me to X at Y" in any order, a day with no time = 9 AM; tomorrow at 1-6 with no am/pm = afternoon. Used by [[hub-hub_timers]].
