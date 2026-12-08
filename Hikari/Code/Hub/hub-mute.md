---
type: code
area: hub
path: hub/mute.py
summary: "Mute: hub stops listening (button, 'mute'/'stop listening', phone/Telegram 'unmute', timer)"
aliases: [mute.py]
tags: [code, hub]
updated: 2026-12-08
---
# hub/mute.py

`Mute(path)`: state in `~/.jarvis-hub/muted.json` (survives restarts). `handle(text)` answers "mute", "stop listening (for 20 minutes / an hour)", "unmute", "start listening"; `active()` ends a timed mute; `watch_button(gpio)` toggles on each press of a sysfs GPIO button (reads 1 when pressed).

Muted = [[hub-nano_hub]]'s wake loop skips the wake model and name spotter (nothing heard, nothing sent). He still speaks reminders. Shown as the `muted` alert on [[hub-oled]] and the phone banner ([[hub-alerts]]). Unmute: button, phone app / Telegram "unmute", or the timer (he can't hear a spoken "unmute").

Button: pin 7 (gpio216) and pin 17 (3.3 V), 10k pull-down from pin 7 to GND; `HUB_MUTE_GPIO=216` in keys.env. Tests: `tests/test_addressed.py`.
