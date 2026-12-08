---
type: code
area: hub
path: hub/presence.py
summary: "LD2410C desk presence sensor: light off when away, OLED dim/off, desk time, held reminders, wake-word CPU saver"
aliases: [presence.py]
tags: [code, hub]
updated: 2026-12-08
---
# hub/presence.py
Desk presence from an LD2410C mmWave sensor on ziad's desk. No sensor, or it stops sending: `present()` is None and the hub behaves exactly as before.
- Wiring (Dec 5): Nano UART, VCC pin 2/4 (5V), GND 6/9, sensor TX → pin 10, RX → pin 8 (`/dev/ttyTHS1`, 256000 baud). Shares only power/ground with the OLED. `install_nano.sh` disables `nvgetty` and adds dialout/gpio. `HUB_PRESENCE` = auto / port / `gpio:<n>` (OUT pin) / off.
- `parse()` LD2410C frames (basic + engineering), `someone()` with `HUB_PRESENCE_MAX_CM`.
- `Presence`: present after a target, away after 90 s without one, unknown after 10 s without readings.
- `Desk` (thread, 1 s tick): light off after `HUB_LIGHTS_AWAY_MIN` (10) away; back on at return only if it turned it off, within 12 h, not in `HUB_PRESENCE_QUIET` (0-7). Any light command pauses it 30 min; routines sleep/movie/mood/party/leaving 4 h (`manual_light`). OLED dim at 2 min, off at 10 (`oled.presence`), HDMI too with `HUB_PRESENCE_MONITOR=1`. Desk stretches → `~/.jarvis-hub/desk.jsonl`; `summary()` → Stats page "Desk time" card, `status()` → live tile. `remind()`: due "remind me in..." while away is held (Telegram ping) and said on return.
- `WakeGate`: while the room is empty `HUB_EMPTY_MIN` (5) min and audio is quiet, skips `model.predict`; a loud chunk feeds the last ~0.6 s back first. Any error = listen.
Tests: `tests/test_presence.py`. Part of [[Room hub]].
Dec 5 (later): `Desk.live()` → `/live` `presence` {present, for_s, dist_cm, moving, energy, today_min}; phone app main page shows a 3-block card (desk here/away, live distance, how long), polled every 3 s; Stats live tiles add Distance.
Dec 5 (voice): `Desk.answer()` + `DESK_ASK` answers "how long have I been sitting at my desk", "how much desk time today", "when did I leave / sit down", "is anyone at my desk" with no model, before the PC/brain in `Hub._answer` (tool `desk`). No sensor: says it cannot see the sensor.
Dec 5 (zones, ziad): one sensor, two `Zone`s (Presence + distance limit + edge margin). Room (`HUB_PRESENCE_ROOM_CM` 300, +50): light off/on, short "Welcome back, sir." after 10+ min out (`HUB_WELCOME_MIN`; not 0-7 unless `HUB_WELCOME_AT_NIGHT=1`), held reminders, `room_empty` for WakeGate. Desk (`HUB_PRESENCE_DESK_CM` 40, +20): OLED, desk time, desk questions, and a debrief (`Hub._debrief` = "update me" report, skipped if nothing new) when he sits down after `HUB_DEBRIEF_MIN` (30) away. `live()` adds `zone` (desk/room/away); the phone card shows it. Sensor reports in 75 cm gates by default, so 40 cm is rough.
Dec 5 (sun, ziad): auto light ON only when the sun is down at home (`sun_times`/`sun_down`, sunrise equation, local, `home=HOME[:2]` from nano_hub) and still not in quiet hours 0-7; auto OFF any time.
Dec 5: quiet hours moved to midnight-7 AM (ziad), for auto light-on and the welcome.
- Dec 5: `Desk.loop` catches a failing tick and logs it, so the light/screen thread never dies.
Dec 7 (good morning, ziad): waking up isn't "away". `morning_due()`: in `HUB_MORNING` hours (5-13), not yet greeted today, and he said good night (`went_to_sleep`, from the sleep routine, 16 h) or last left the desk before 4 AM. Then his first return (desk, or room after 10+ min out) says `morning()` (`Hub._good_morning` = short briefing) plus held reminders instead of the welcome back / debrief; a desk return after a good morning skips the debrief. His own "good morning" routine calls `said_good_morning`.
Dec 8 (Stats page, ziad): `desk_summary` adds `total_min`, `prev_total_min` (period before), `best_day`, `stretches`, `longest_min`, `avg_stretch_min`, `long_sits` (60+ min), `hours` (avg min per hour of day) and `today` {timeline [[start,end] minute of day], first, last, stretches, breaks, longest_min, longest_break_min}. `summary()` loads 2x days for the comparison. `days` rows unchanged.
