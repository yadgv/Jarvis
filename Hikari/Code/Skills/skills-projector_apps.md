---
type: code
area: skills
path: skills/projector_apps.py
summary: "Voice for the projector desk apps: put/take things on the desk, what's on it, save/load desk layouts"
aliases: [projector_apps.py]
tags: [code, skills, projector]
updated: 2026-12-16
---
# skills/projector_apps.py

Tools: `desk_add` (kind or his words as `request`), `desk_remove`, `desk_list`, `desk_layout` (save/load/list/delete). `parse(t)` runs in brain/offline.py before `layouts.parse` and the timer rule, so "put a 10 minute timer on the desk" makes a desk timer, not a PC timer. Desk layouts are "desk" phrases ("save this desk as study", "load my study desk"); "layout" alone stays [[skills-layouts]] (windows).

Try: "put the arc reactor hologram on the desk", "add a sticky note saying buy milk to my desk", "put a ruler on the desk", "add a shape pad to the desk", "take the timer off the desk", "clear the desk", "what's on my desk?". Apps: [[Projector desk apps]].
