---
type: plan
tags: [plan, hardware, hub, vision, projector]
summary: "ACTIVE (Dec 16): projected Hikari (wall + desk), camera calibration, paper drawings, finger interaction, Arduino sim, wall media"
updated: 2026-12-16
status: active
---
# Projector and camera plan

**Dec 16: ACTIVE.** ziad plugs the projector into the PC (no Display Nano for now): Mode 1 wall (ambient, Minecraft music art), Mode 2 desk (projector + camera pointing down, hands tracked, objects movable). Core built: [[Projector design]]. Built in parallel: projector/wall/, projector/desk/ (hands + calibration), projector/apps/.

**Dec 11:** the webcam part without the projector is built (presence, look/read/homework, room watch, wave, break nudges): see [[camera]], [[skills-camera]]. Projector phases still on hold.

**Status: ON HOLD** until the projector, camera and second Jetson Nano 2GB arrive. Docs only, no code yet.

## Goal
Hikari shows itself on a surface and can see what you do on it.
- **Wall mode:** big view. Stats, videos, explanations/diagrams, maybe movies.
- **Desk mode:** projected on the mouse pad. Small, minimal stats (time, next event, timer, music, prayer).
- Later: draw on paper and Hikari reads it; move projected Arduino parts with your finger and wire them in a simulation.

## Hardware
| Item | Role | Status |
|---|---|---|
| Projector | Shows the display (wall or desk) | Model unknown |
| Camera | Sees the projected area, paper and hands | Model unknown |
| Jetson Nano 2GB #2 | "Display Nano": drives the projector, streams camera frames | Arriving |
| Jetson Nano 2GB #1 | Room hub (voice), see [[Room hub]] / [[Jetson Nano]] | In use |
| PC | All vision (calibration, OCR, hand tracking), heavy logic | In use |

### Open questions (answer when it arrives)
- Projector: native resolution, lumens (ANSI), throw ratio, HDMI input, keystone/zoom, fan noise, short-throw or not.
- Can it focus at desk distance (about 40 to 70 cm) as well as on the wall? Does it need a mount/arm to point down at the mouse pad?
- One projector switching wall/desk (needs a tilting mount or mirror) or fixed to one place?
- Camera: USB (UVC) or CSI? Resolution and FPS (want 720p at 30 fps+), field of view, autofocus/auto-exposure can be locked?
- Where does the camera sit: next to the projector lens (best) and does it see the whole projected area?
- Room light at desk and wall; wall colour (white/grey matte is best for movies).
- Audio for wall media: projector speaker, EMEET, or PC speakers?
- Does the Display Nano have Wi-Fi like hub Nano #1 (another TP-Link AX900 or ethernet)?

## Architecture
```
            voice                 HTTP/WebSocket                 HDMI
 ziad ───> Room hub Nano ───────> PC Hikari  ──────────────> Display Nano ───> Projector
                                    ^   |  (screen state JSON,         |
                                    |   |   video URLs)                |
                                    |   v                              |
                      camera frames |  vision: calibration, OCR,       | USB/CSI
                      (MJPEG/WS)    |  MediaPipe hands, diagram parse  v
                                    └──────────────────────────────  Camera
```
- **Display Nano is thin.** It runs Chromium in kiosk mode on a fullscreen web app (Ultron/violet [[theme]] style), plus a tiny stdlib Python 3.8 server that (a) serves the app, (b) streams camera frames to the PC. No ML on it: the 2GB Nano can't do hand tracking and the display at once.
- **PC does the thinking.** A new PC module (e.g. `projector/` or `skills/projector.py`) owns calibration, vision and what to show, and pushes screen state to the Display Nano over WebSocket.
- **PC off:** Display Nano falls back to the desk/wall stats it can get itself (time, weather, next event from hub Nano #1). No camera features.
- Voice commands come through the normal path ([[Room hub]] → PC skills), e.g. "wall mode", "desk mode", "show my stats", "play this on the wall".

### Data flow
1. Voice: "Hikari, wall mode" → hub Nano → PC skill → `{"mode":"wall"}` over WebSocket → web app switches layout.
2. Camera: Display Nano grabs frames (GStreamer/v4l2, 720p) → MJPEG or WebSocket stream to PC on LAN.
3. Vision on PC: frame → undistort → homography (camera → projector pixels) → OCR / hand landmarks / shape detection.
4. Result → PC decides → screen state JSON → Display Nano renders (drawn in projector pixel space).
5. Target loop latency for finger interaction: under 150 ms end to end.

## Phases

### Phase 1: projected display (wall + desk modes)
Tasks
- Set up Display Nano: JetPack, Wi-Fi, auto-login, Chromium kiosk on boot (systemd user service), screen blanking off.
- Fullscreen web app (HTML/JS, reuse [[theme]] colours and orb.js from the [[Phone app]]): two layouts.
  - Wall: big orb, clock, weather, calendar, system/hub stats, a content panel for explanations and diagrams.
  - Desk: tiny, high-contrast, black background (black = no light), only 3 to 4 items sized for the mouse pad.
- WebSocket from PC (or hub Nano when PC is off) for mode + content updates.
- Voice skill: "wall mode", "desk mode", "projector off/on", "show X on the wall".
- Fit the desk layout to the mouse pad with a simple 4-corner warp in CSS (`matrix3d`) set by hand until Phase 2.
Acceptance
- Display Nano boots straight into the app in under 60 s with no keyboard.
- Saying "wall mode"/"desk mode" switches layout in under 2 s.
- Desk text readable from the chair; nothing spills off the mouse pad.
- Works with PC off (fallback stats).

### Phase 2: camera-projector calibration
Tasks
- Camera intrinsics once (OpenCV chessboard, `calibrateCamera`), saved to a JSON file.
- Projector shows 4 corner markers (ArUco) at known projector pixels; camera finds them; `cv2.findHomography` maps camera → projector space. Save per mode (wall, desk).
- "Hikari, calibrate" re-runs it; auto re-check on startup and when markers drift.
- Lock camera exposure/white balance during calibration and tracking.
Acceptance
- A point touched on the desk maps to the right projector pixel within 5 mm (desk) / 2 cm (wall).
- Recalibration takes under 10 s and needs no mouse/keyboard.
- Survives a reboot (saved calibration loads).

### Phase 3 (maybe, Dec 3: research-heavy for a 2 GB Nano): draw on paper, Hikari picks it up
Tasks
- Detect a sheet of paper in the camera view (contour + perspective warp).
- On "Hikari, read this" / "what did I draw": grab a clean frame, warp to top-down, send to PC vision.
- Text: local OCR first (free, e.g. Tesseract/EasyOCR on PC); diagrams/sketches: free vision model first, Claude vision only as last resort and only after asking ([[Cost first]]).
- Results go to the whiteboard / notes / diagram skills (e.g. hand-drawn circuit → [[skills-diagram]]).
- Optional: project a highlight box around what was read.
Acceptance
- Neat handwritten line of text read correctly at least 9 times in 10.
- A simple box-and-arrow sketch turns into a matching diagram.
- No paid call happens without a spoken yes.

### Phase 4 (maybe, Dec 3): finger interaction + Arduino simulation
Tasks
- MediaPipe Hands on the PC on the camera stream; index fingertip → homography → projector pixel.
- Gestures: point = cursor, pinch (thumb+index) = grab/drop, hold 1 s = select. Touch detection by fingertip dwell (no depth camera); consider a second view or shadow cue later.
- Wokwi-style web sim in the projected app: parts (Arduino Uno, LED, resistor, button, servo, breadboard) as SVG; drag with finger, wire by pinching pin to pin.
- Simulation: start simple (digital pins, LED on/off, button) in JS; later look at running real sketches (e.g. avr8js, which Wokwi open-sourced) and link to [[skills-arduino]] to flash the real board.
- Voice combos: "add an LED", "connect pin 13 to the LED", "run it".
Acceptance
- Fingertip cursor lands within 1 cm of the real fingertip on the desk at 20 fps or better.
- Can place an Uno + LED + resistor and wire them with fingers only in under 2 min.
- Blink sketch runs in the sim and the projected LED blinks.

### Phase 5: wall media
Tasks
- "Play X on the wall": YouTube/local video fullscreen in the web app (or mpv on the Display Nano with hardware decode for local files).
- Explanations: Hikari pushes diagrams/slides/3D ([[skills-visuals]], [[skills-viewer3d]]) to the wall while talking.
- Movies: only in a dark room; dim LEDs/Govee bulb on play ([[Govee bulb]]), pause on "pause".
- Audio route decided in open questions.
Acceptance
- 1080p (or projector native) video plays smoothly for 30 min with no dropped audio.
- Voice play/pause/stop works while video is playing.
- Ducking works when Hikari talks over media.

## Constraints
- 2GB Nano: display + camera streaming only. All vision runs on the PC.
- Mouse pad area is small: desk mode is minimal, large touch targets (at least 2 cm), no dense text.
- Movies need contrast: dark room, matte light wall; daylight = stats only.
- Projector light on hands/paper confuses vision: briefly show black/white frame when capturing, or use IR later.
- Hub code rules: Python 3.8, stdlib-light ([[AI Start Here]]).
- Free first, Claude last, ask before paid calls.

## Risks
| Risk | Mitigation |
|---|---|
| Projector can't focus at desk distance or is too dim | Check specs on arrival; wall-only fallback; mirror/arm mount |
| Camera auto-exposure fights the projector light | Lock exposure; capture between projected frames; pick a camera with manual controls |
| Touch vs hover is unreliable with one RGB camera | Dwell/pinch gestures instead of taps; later depth camera or second angle |
| Latency PC ↔ Nano over Wi-Fi too high | Lower resolution/FPS, MJPEG over LAN, wired ethernet if needed |
| Calibration drifts when projector/camera bumped | Rigid mount together; auto re-check markers on start |
| 2GB RAM runs out with Chromium + video | Lightweight page, swap file, mpv for video, no other services |
| Movies look washed out | Only in a dark room; keep as a nice-to-have |

## First steps when hardware arrives
1. Fill in the open questions above (models, specs, mount, distance).
2. Flash Display Nano, Wi-Fi up (reuse the RTL8851BU steps from [[Jetson Nano]]), SSH in.
3. Plug in projector; Chromium kiosk showing a test page; check focus and brightness at the wall and on the mouse pad.
4. Plug in camera; `v4l2-ctl --list-formats-ext`; stream to PC and check FPS/latency.
5. Decide mounting (fixed vs tilting) and record it in [[Decisions log]].
6. Start Phase 1.

## Related
[[Room hub]] · [[Jetson Nano]] · [[Hardware MOC]] · [[Smarter Hikari]] · [[theme]] · [[Phone app]]
