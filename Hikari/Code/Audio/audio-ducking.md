---
type: code
area: audio
path: audio/ducking.py
summary: "Turns music down while Hikari listens and talks, then back up"
aliases: [ducking.py]
tags: [code, audio]
updated: 2026-12-01
---
# audio/ducking.py

Turns music down while Hikari listens and talks, then back up.

## Docstring (more)
Idea from Home Assistant's linux-voice-assistant (github.com/OHF-Voice/
linux-voice-assistant, Apache-2.0), which ducks its media player during a
conversation. On Windows each app has its own volume in the mixer; pycaw
(pip install pycaw) sets it for the apps in config.DUCK_APPS only, so
Hikari's own voice stays at full volume. Elsewhere this does nothing.

## Public names
- `duck`
- `restore`

## Lines
59

Part of [[Audio MOC]]
