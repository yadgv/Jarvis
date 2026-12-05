---
type: code
area: hub
path: hub/oled.py
summary: "The little 128x64 OLED on the room hub: animated eyes per state, clock, song scroll"
aliases: [oled.py]
tags: [code, hub]
updated: 2026-12-05
---
# hub/oled.py

The little 128x64 OLED on the room hub (SSD1306 or SH1106 over I2C).

## Docstring (more)
Wiring on the Jetson Nano's 40-pin header (I2C bus 1):
  VCC -> pin 1 (3.3V)   GND -> pin 6   SDA -> pin 3   SCL -> pin 5
Check it's seen:  sudo i2cdetect -y -r 1   (shows 3c, sometimes 3d)
A 1.3" screen is usually an SH1106: put HUB_OLED_SH1106=1 in ~/.jarvis-hub/keys.env if the picture
is shifted or has a stripe down the side. HUB_OLED=0 turns the screen off.

A face drawn with Pillow shapes (no image files), redrawn at ~5 fps but only sent over I2C when the picture changes:
- idle: eyes that blink every 4 s, taking turns with a big HH:MM clock and the date (12 s face, 8 s clock); shifts a pixel or two each minute against burn-in.
- listening: wide eyes. thinking: eyes look side to side + a 3-dot spinner top right. speaking: eyes + a pulsing bar.
- alerts ([[hub-alerts]]): while idle and something is wrong, a third turn (6 s) shows a warning triangle + the alert texts; a new alert pops up at once for 8 s. Normal screens otherwise.
- Hikari's words (2 lines) go under the face; a playing song (`song()`, asked every 2 s) scrolls along the bottom when too long.
`frame(state, text, song, now, t, fonts, alerts, pop)` draws one picture with no screen (tests: `tests/test_oled.py`). Runs on Python 3.8 (the Nano).

## Public names
- `pages`, `frame`, `load_fonts`
- `wrap`
- `Screen` (class)
- `start`
- `show`

## Lines
~225

Part of [[Room hub]]
Dec 5: `presence(level)` from [[hub-presence]]: dim (contrast 1) or display off while idle and he's away; any state change wakes it.
