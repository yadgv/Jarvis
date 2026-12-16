---
type: code
area: skills
path: skills/projector.py
summary: "Projector voice tools: wall/desk mode, on/off, status, brightness, test pattern, screens; quick commands need no model"
aliases: [projector.py]
tags: [code, skills, projector]
updated: 2026-12-16
---
# skills/projector.py

Tools: `projector_mode` (wall, desk, off, on, status, toggle), `projector_brightness`, `projector_test`, `projector_screens`. `parse(t)` is called by brain/offline.py before any model. "What mode are you in" only means the projector while it's on (else focus/game mode or the model answer).

Core: [[projector-core]], [[Projector design]].
- With `PROJECTOR_ON_HUB` (default on) the PC runs these on the room hub instead ([[hub-hub_projector]]).
