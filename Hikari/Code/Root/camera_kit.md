---
type: code
area: root
path: camera_kit.py
summary: "Camera wave 2 (PC + hub, py3.8): item memory, page/whiteboard scans, posture + eye breaks, desk timeline, timelapse, package watch, gesture shortcuts, colour, QR/barcode, light, privacy timer, health, hand pointer"
aliases: [camera_kit.py]
tags: [code, root, camera, hub]
updated: 2026-12-22
---
# camera_kit.py

A `Kit` hangs off a [[camera]] `Eye` (`eye.extras`, called after every frame; one failing never stops the loop) and answers spoken commands (`command(text)` -> `Kit.handle`). Hub: `_camera_cmd` asks the kit first ([[hub-nano_hub]]). PC: tool `camera_more(request)` ([[skills-camera]]). Settings in `camera_kit.json`.

Every watcher is OFF until he turns it on (by voice or the phone camera page "Smart features"):
- **Item memory** (`items`): when the desk's been still 20 s, at most every 10 min, a free vision model lists small losable things + where -> `camera_items.json` (words + times). "Remember what's on my desk" does one now. "Where are my keys?" answers from the log; non-things ("my packages", files) fall through to other skills.
- **Scans**: "scan this page / the whiteboard": `find_page` (biggest 4-sided outline) -> `straighten` (perspective warp) -> `clean_page` (divide by blur, shadows out) -> free vision transcribes Markdown -> `save_scan` note + JPEG (PC: `~/Documents/Hikari Scans`, hub: `~/.jarvis-hub/scans` + Telegram).
- **Posture** (`posture`): head 0.12 lower or 1.45x wider than his usual (median of upright samples) for 60 s -> nudge, 15 min apart. "I'm sitting straight" recalibrates. **Eye breaks** (`eyes`): 20-20-20 every 20 min in view (2 min away resets), held in game mode.
- **Desk timeline** (`timeline`): desk stretches per day in `camera_timeline.json` (14 days, times only). "How long was I at my desk today/yesterday?"
- **Timelapse**: "start a timelapse of my lego build (every 10 seconds)": JPEG every 30 s (default), "stop the timelapse" -> MP4 (mp4v, 12 fps). PC: `~/Videos/Hikari Timelapses`. Privacy mode stops it.
- **Package watch** (`package`): `LeftBehind` compares the still scene with the one before the last movement; a new patch (3%+ of the view) staying 20 s -> photo to phone. Whole-picture changes (>50%, lights) reset.
- **Gesture shortcuts** (`shortcuts`): GPU hand points -> `gesture_from_kp` (thumbs up/down, peace, point, fist, three, rock); OpenCV fallback only peace/three (finger gaps). Held 0.8 s, 4 s cooldown. Map: "map peace sign to next song" or the page's dropdowns; actions yes/no/play_pause/next/previous/volume/stop_talking/lights/photo or `say:<anything>` (run as if said). Open palm stays hand control's.
- **Hand pointer** (`pointer`): index fingertip + pinch (0..1) in `kit.pointer`, hub `GET /camera/hand`, for the desk projector threads.
- **Auto lights** (`auto_lights`): at the desk and brightness < 45/255 for 60 s -> light on, once per 30 min.
- Local, no model: colour picker (median of the centre, nearest of 30 names + hex), QR (OpenCV) and barcodes (OpenCV 4.8+), UPC -> free upcitemdb trial -> deal finder ([[deals]]); "how bright is it?".
- **Privacy shutter**: "privacy mode for 30 minutes" = camera off (light off), `privacy_until` saved, back on by itself.
- **Health**: `health()` checks OpenCV, on, opened, frame age/fps, light, focus (Laplacian variance < 40 = blurry/dirty lens), GPU, errors; hub `GET /camera/health`, phone page Health card, "camera health".
- One-shot free-vision questions (`QUESTIONS`): recipe, plant, pet, desk tidy, bag (his checklist in settings `bag`), drawing, count, translate, food, book, outfit, room, "can you see my phone".

Wave-2 jobs never use Claude (free vision only). Tests: tests/test_camera_kit.py. Part of [[Root files MOC]].

- Dec 17: Timeline writes camera_timeline.json only when desk time changed (was every 5 s in an empty room).
- Dec 21: finger rule shared with [[camera]] (`finger_straight`); hand joint names were reversed, so shortcuts were misread too. An open palm is hand control's sign, not a shortcut: with only shortcuts on, the log says hand control is off.

- Dec 22: colour and "what's on my desk" say it's too dark instead of guessing (`TOO_DARK` 20/255); health of a closed camera is one plain sentence; scans and codes use the 960x720 picture.
- Dec 22: a sign needs at least 3 of the 4 fingers really seen (unseen ones counted as curled, so a resting hand was "point" ~25 times in 8 min) and the hand down for 2 s before the same sign fires again.
