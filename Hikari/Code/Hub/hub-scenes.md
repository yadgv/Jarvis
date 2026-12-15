---
type: code
tags: [code, hub, phone]
summary: "His own scenes (light + music) by voice or the phone app's Scenes sheet; built-in routines runnable from the app"
updated: 2026-12-15
path: hub/scenes.py
area: hub
aliases: [scenes.py]
---
# hub-scenes

`hub/scenes.py`: `Scenes(folder, light, play, stop, builtin_run)`. Saved in `~/.jarvis-hub/scenes.json` (max 30).
- Voice (`answer`): "make a scene called X with purple lights at 40% and play Y", "X scene" / "start X" / "X mode", "what scenes do I have", "delete the X scene". Called first in `Hub.macro` ([[hub-nano_hub]]) so the whole sentence is seen before splitting on "and".
- A scene: lights off, or colour (govee names) + brightness; music to play, or stop. Built-in names (sleep, morning, mood, focus, party, movie, leaving, home) are reserved; `BUILTIN` maps them to their phrase so the app can run them through `Hub.macro`.
- Phone: `GET /scenes`, `POST /scenes {"run"|"save"|"delete"}` ([[hub-phone_api]] routes). App: half-moon button > Scenes sheet; `/?scene=name` deep link; manifest shortcuts.
