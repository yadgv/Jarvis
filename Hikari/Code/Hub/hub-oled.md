---
type: code
area: hub
path: hub/oled.py
summary: "The little 128x64 OLED on the room hub (SSD1306 or SH1106 over I2C)"
aliases: [oled.py]
tags: [code, hub]
updated: 2026-12-01
---
# hub/oled.py

The little 128x64 OLED on the room hub (SSD1306 or SH1106 over I2C).

## Docstring (more)
Wiring on the Jetson Nano's 40-pin header (I2C bus 1):
  VCC -> pin 1 (3.3V)   GND -> pin 6   SDA -> pin 3   SCL -> pin 5
Check it's seen:  sudo i2cdetect -y -r 1   (shows 3c, sometimes 3d)
A 1.3" screen is usually an SH1106: put HUB_OLED_SH1106=1 in ~/.jarvis-hub/keys.env if the picture
is shifted or has a stripe down the side. HUB_OLED=0 turns the screen off.

Shows the clock and the song when idle, and listening / thinking / speaking with the words while
he's talking to Hikari. Runs on Python 3.8 (the Nano).

## Public names
- `pages`
- `wrap`
- `Screen` (class)
- `start`
- `show`

## Lines
155

Part of [[Room hub]]
