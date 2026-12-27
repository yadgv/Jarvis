---
type: code
area: hub
path: hub/mute.py
summary: "Mute: hub stops listening (button, 'mute'/'stop listening', phone/Telegram 'unmute', timer)"
aliases: [mute.py]
tags: [code, hub]
updated: 2026-12-27
---
# hub/mute.py

`Mute(path)`: state in `~/.jarvis-hub/muted.json` (survives restarts). `handle(text)` answers "mute", "stop listening (for 20 minutes / an hour)", "unmute", "start listening"; `active()` ends a timed mute; `watch_button(gpio)` toggles on each press of a sysfs GPIO button (reads 1 when pressed).

Muted = [[hub-nano_hub]]'s wake loop skips the wake model and name spotter (nothing heard, nothing sent). He still speaks reminders. Shown as the `muted` alert on [[hub-oled]] and the phone banner ([[hub-alerts]]). Unmute: button, phone app / Telegram "unmute", or the timer (he can't hear a spoken "unmute").

Button: pin 7 (gpio216) and pin 17 (3.3 V), 10k pull-down from pin 7 to GND; `HUB_MUTE_GPIO=216` in keys.env. Tests: `tests/test_addressed.py`.

Dec 11 (random mutes): `watch_button` needs 3 reads in a row (0.15 s) for a press, after a held release; a pin that starts high is ignored; 4 presses in 30 s = loose/floating wire, so the button turns itself off and undoes the mute. Every change is logged as `mute: on/off (why)` (button, voice, telegram, phone, hand control, loose button). Tests: `tests/test_hub_hearing.py`.

Dec 27: "are you muted?" gets the real state (`status()`); the chat brain said "I'm not muted" while he was. Tests: `tests/test_live_dec27.py`.
