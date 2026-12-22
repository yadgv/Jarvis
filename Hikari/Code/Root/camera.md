---
type: code
area: root
path: camera.py
summary: "Webcam core (PC + hub, py3.8): motion/person presence, hand control (opt-in), break nudges, room watch snapshots, free vision, camera on/off; nothing recorded"
aliases: [camera.py]
tags: [code, root, camera, hub]
updated: 2026-12-22
---
# camera.py

One USB webcam (Logitech C510/C525, 720p) on the PC or the hub Nano. `Eye` samples 1 small grey frame/s (bursts to ~6/s for 4 s after a big motion, to catch a gesture), motion by frame difference, a person check (OpenCV's bundled upper-body/face *detectors*, never who) every 10 s only while someone might be there. Hooks: `on_presence`, `on_wave`, `on_nudge` (held while `busy()`), `on_alert` (room watch), `away()`, `paused()`.

Privacy: frames in memory only; a picture leaves only for a question he asked or a room-watch alert he turned on. "Camera off" releases the device (LED off), remembered in `camera.json`.

Seeing it: "show me the camera" sends one picture to Telegram (hub or PC). Live view: hub phone page `/camera.html` (phone token), while the preview is on (on by default since Dec 11, ziad; off on the page or "turn off camera preview"); about 1 frame/s while the page is open.

Opening (`open_device`): Linux tries V4L2 on /dev/video<n> with MJPG, then the camera's own format, then the other /dev/video nodes, and keeps a frame-test; `LAST_OPEN` says what was tried. Opens by /dev path only (no index opens), the node that worked is saved as `device` in camera.json and tried first (ziad's C510 = /dev/video3); failed opens back off 5 s to 2 min; OpenCV logging is silenced. The preview never opens the camera itself. The loop never opens the camera twice (a second open = "busy").

Orientation (Dec 11, ziad 'flip the feed'): settings `mirror` (default ON, selfie view) and `flip` (180 deg), toggles on the camera page; `orient()` runs at the top of `step`, so detection, skeleton and preview match. `snapshot()` (vision, Telegram) undoes the mirror so labels/homework read right.

GPU (Dec 11, later): on the hub `Eye(gpu=GpuVision())` gets body + hand skeletons from [[hub-gpu_vision]] (~12 looks/s in fast mode, every 10 s idle); heads/people come from the body pose, hand control counts straight fingers from the 21 hand points (`hand_from_kp`), skeleton lines drawn on the preview. No helper = OpenCV path unchanged. `stats()` feeds the phone camera page; settings add `sensitivity` (low/normal/high x motion thresholds); `reset_camera()` = USB reset from the page.

Hand control (Dec 11, replaces the wave after random mutes): OFF by default (setting `gesture`, "turn on hand control"; old `wave` key ignored). `find_palm` = skin-colour (YCrCb) blob outside head/body zones, fingers counted from convexity defects; `PalmHold` triggers only on an open hand (4+ fingers) held still (drift <8%) for 1.5 s, 6 s cooldown. Every trigger logs `camera: hand control triggered: <reason>` (hub log + activity). Waving does nothing. `Wave` now only draws the hand path. Wave (Dec 11, after false mutes): tracks the biggest patch that changed since the last frame (the hand), needs 4 side-to-side turns of 10%+ of the picture within 2 s with no pause over 0.5 s, ignores whole-picture changes (>35%, light/exposure) and wide patches; 8 s cooldown. Preview ~12 fps while the page is open (loop speeds up via `viewing_until`); `draw_overlay` = skeleton: violet moving areas, gold hand box + path, green people, status line (setting `overlay`, button on the page). No MediaPipe: no wheels for JetPack 4 / py3.8.

Head vs hand (Dec 11, it tracked his head): while moving/previewing, a face cascade finds his head every 0.4 s (`find_heads`); `body_zones` (head ±35% wide, from just above it down) is ignored by the hand tracker. A hand above the head or out to the side still counts. Heads draw as green "person" boxes.

Stuck camera (Dec 11, worked only after a replug): `usb_reset` resets its USB port (USBDEVFS_RESET on /dev/bus/usb/BBB/DDD) when it won't open or stops sending pictures; hub exits cleanly on SIGTERM and `Eye.close` releases it (atexit); install_nano.sh adds udev rule 71-hikari-webcam.rules (autosuspend off, video group can reset); service has SupplementaryGroups=audio video.

Errors: a frame or preview that throws never stops the loop; `fail()` logs it and drops to a safe mode (1 fps, no skeleton) for 10 min; `error()` shows on the camera page and in status.

Troubleshooting: `diagnose()` (OpenCV? /dev/video*? video group? opens? sends frames?) answers "camera check" / "why isn't the camera working", is logged when the camera won't open, and shows on the camera page. The hub pip-installs OpenCV itself if an update brought the code without it (`install_opencv`).

`free_look()` = Gemini then GitHub Models (requests only, works on the hub). `command()` parses spoken camera commands; `loose=True` (hub) also catches any sentence about the camera or holding something up. The hub tries its own camera first and hands to the PC only when it can't see (no OpenCV / no device) and the PC is up.

## Public names
- `Eye`, `Motion`, `Wave`, `SitTimer`, `Settings`, `free_look`, `command`, `QUESTIONS`, `LOOK_SYSTEM`, `jpeg`, `open_device`

Used by [[skills-camera]] (PC) and [[hub-nano_hub]]. Part of [[Root files MOC]]

Extras (Dec 16): `Eye.extras` = fns(eye, frame, now, events) run after each frame (errors logged once a minute, never fatal); `Eye.want_hands()` asks the GPU for hand skeletons when gesture shortcuts or hand tracking are on. Used by [[camera_kit]].

Skeleton overlay (Dec 16, "camera doesn't show the skeleton anymore"): `Eye.overlay_skeleton(now)` keeps the last GPU skeleton for up to 3 s (2x pose lag, was a flat 1 s) and, when there's none, writes why on the preview's status line (`no skeleton: <gpu why>` or `skeleton late (GPU busy)`). The skeleton only ever comes from the GPU pose helper (hikari-vision); on OpenCV there are only boxes.

Skeleton gone for good (Dec 17 fix): the hub's power guard ([[hub-power_guard]]) put the camera in the error safe mode (no overlay) for 15 min and re-armed it every minute while eco/cool lasted (OC alarms, heat), and never lifted it on `full`, so the skeleton vanished forever. Now `Eye.eco(seconds, why)` is separate: slower loop (`ECO_VIEW_EVERY` ~4 fps), skeleton stays (kept 3 s), status line says `power saving (why)`, `stats()['eco']`; `full` lifts it. Error safe mode (`fail`) is 60 s, doubling to 10 min only while errors keep coming (`stats()['safe_s']`). The GPU pose thread can't die (try/finally), and a job older than `GPU_STUCK` 15 s restarts it (`_gpu_thread`). `GpuVision` rests 3, 6, 12 ... 30 s after misses (was a flat 30 s), 1 s look timeout (was 0.6).
- Dec 17: `GPU_EVERY` 0.08 (max ~12 poses/s, was 25/s) to leave CPU for the rest of the Nano.

- Dec 17: `HIKARI_NO_CV2=1` (set by nano_hub on HUB_ROLE=ai) skips `import cv2`; `camera.cv2` is then None.
- Dec 18 ("gestures dont work"): hands were only looked for in fast mode (big move or preview open), so a sign held still was never seen. Now `hand_watch`: hand control / gesture shortcuts / pointer on + him in view (30 s) = GPU hand looks every `HAND_WATCH_EVERY` 0.25 s and the loop runs at that rate. `GpuVision` waits up to `HAND_LOAD_TIMEOUT` 30 s when the hand model is cold (no hand answer in `HAND_COLD` 100 s; it dropped the first hand look at 1 s before). hub/gpu_vision.py keeps a connection 60 s (was 10 s, the idle look every ~10 s lost every other one).
- Dec 21 (open palm never worked): NVIDIA's resnet18-hand counts joints from the tip in (`_1` = fingertip, `_4` = knuckle; its hand_pose.json links palm to `*_4`), our code read them the other way, so an open hand had 0 straight fingers. `GpuVision.look` now renames them once (`tips_last`) to knuckle-first order for everyone (hand control, [[camera_kit]] shortcuts, desk mode [[projector-desk]]). `finger_straight` = tip > 1.1x middle joint from the wrist (was 1.25, too tight for a real hand). `PalmHold` forgives 0.7 s gaps. A hand look may take `HAND_LOAD_TIMEOUT` + 5 s before it counts as stuck. A hand that doesn't trigger logs `camera: hand seen, no trigger: <why> (points, each finger yes/no/?)`, same reason once a minute; also `stats()['hand_why']`.

Dec 22 (tested on Nano A, Logitech C270 on /dev/video2):
- "Camera off" could crash the hub (SEGV 00:31): the phone's thread released the device while the loop was inside `cap.read()`. `cap_lock` now covers read and release (`_read`, `_close`). 20 off/on in a row, no crash.
- Capture is 960x720 MJPG on Linux (same 4:3 view as 640x480; 1280x720 crops it and would shift the projector calibration). `step` shrinks to 640 wide for motion/GPU/preview (`eye.frame`); the full picture is `eye.big`, read with `full_frame()`, used by `snapshot` and [[camera_kit]].
- Opening skips the black second while exposure settles; a stale buffered picture is dropped after a pause (`_read`).
- `free_look` = Gemini Flash, Flash Lite, Groq qwen, GitHub Models, the next asked after 4 s (`VISION_HEDGE`), first answer wins, slow/failing ones go last for 10 min. Was 46 s when Flash was overloaded, now about 5.
- `why_closed` says `BUSY` while a call app holds the PC camera (it said "starting"). `snapshot` doesn't grab a paused camera.
- `PalmHold` needs the hand down for 2 s before it fires again.
- In dim light the C270 drops to 7.5 fps (long exposure). Forcing 15 fps halves the brightness, so it's left on auto.
- Nano A hung at 00:43 (thread in `usb_kill_urb`, only a power cycle clears it): `usb_reset` on a webcam whose old stream was still open, leaked by the update restart. [[updater]] no longer leaks it, and `Eye.start` closes any inherited `/dev/video*` files first (`drop_leftover`).
