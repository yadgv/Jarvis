---
type: code
area: skills
path: skills/camera.py
summary: "Webcam on the PC (or the hub's via /camera/snap): what's this / read label / pointing / homework (free vision first, Claude only after yes), camera switches"
aliases: [camera.py]
tags: [code, skills, camera]
updated: 2026-12-22
---
# skills/camera.py

Tools `look_with_camera` (kind look/read/point/homework) and `camera_settings` (on/off, room watch, wave, break nudges, status). Picture from the PC camera, else the hub's (`room_hub.hub_snapshot`). [[brain-vision]] first; Claude via `screen.create` raises PaidNeeded until he says yes.

PC watcher ([[camera]] `Eye`): wave = stop talking or media play/pause; break nudge via `timers.announce`, none during game mode; room watch photo to Telegram (temp file deleted); lets go of the camera while Zoom/Teams/Discord/OBS run. `recently_seen()` keeps [[skills-phone]] `away()` false while he's in view. memory/camera.json.

## Public names
- `look_with_camera`, `camera_settings`, `start`, `recently_seen`, `eye`

Part of [[Skills]]

Wave 2 (Dec 16): tool `camera_more(request)` passes his words to [[camera_kit]] (`kit()`); hooks: free vision only, govee lights, media keys / `tts.stop` / `main.respond` for gesture actions, deal finder for barcodes, QR links via `phone.notify`.

Dec 22: when the PC camera is closed (Discord/Zoom open) the room camera answers: status/health gives both, other `camera_more` jobs go to the hub (`room_hub.hub_camera` -> `POST /camera/do`, pairing token).
