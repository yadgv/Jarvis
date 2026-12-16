---
type: code
area: skills
path: skills/desk.py
summary: "Desk mode voice: 'calibrate the desk', nudge the cursor, reset nudge, hand tracking status; quick commands need no model"
aliases: [desk.py]
tags: [code, skills, projector, desk]
updated: 2026-12-16
---
# skills/desk.py

Tool `desk_control` (calibrate, nudge + direction + amount, reset_nudge, status). `parse(t)` runs in brain/offline.py right after the projector's. Needs desk mode on ([[skills-projector]]). Tracking: [[projector-desk]].
- With `PROJECTOR_ON_HUB` (default on) the PC runs these on the room hub instead ([[hub-hub_projector]]).
