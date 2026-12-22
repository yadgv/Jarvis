---
type: code
area: projector
path: projector/desk/
summary: "Desk mode: hand tracking (MediaPipe, OpenCV fallback), camera->projector calibration, gestures -> Events, DeskMode overlay"
aliases: [projector/desk]
tags: [code, projector, vision, desk]
updated: 2026-12-21
---
# projector/desk/

Projector points down at the desk, a webcam looks down too; Hikari follows his hands. Core interface: [[Projector design]], [[projector-core]].

| File | What |
|---|---|
| `__init__.py` | `DeskMode` (`MODE`): starts the tracker, draws fingertip cursors, tap ring, calibration dots; `active()` |
| `hands.py` | `Hand`, `MediaPipeHands` (tasks API, model downloaded to memory/hand_landmarker.task), `ContourHands` (OpenCV skin fallback, no pinch), `OneEuro` smoothing, `Tracks` (steady ids) |
| `calibrate.py` | 3x3 dots + key dot, lit-minus-dark blobs, homography; tries all 8 flips/turns so a mirrored/sideways camera still works; nudge. memory/desk_calibration.json |
| `gestures.py` | hover (`hand_move`, data dwell/pinching), pinch start/move/end (hysteresis 0.32/0.45 hand sizes), dwell tap 0.7 s, fist, open palm, two-hand pinch zoom/rotate on `pinch_move.data` |
| `tracker.py` | `DeskTracker(folder)`: `start()`, `stop()`, `subscribe(cb) -> off`, `process(frame)`, `feed_hands()`, `calibrate(done)`, `status()`. Posts every Event to `projector.events.post`. Holds the webcam; the room camera Eye lets go (its `paused` hook is wrapped at runtime) |
| `eye.py` | Hub: `EyeSource`/`EyeHands` read the room hub camera Eye's frames + GPU hand points (no MediaPipe on the Nano), `want_hands` ([[hub-hub_projector]]) |
| `fake.py` | `synth_hand`, `Script` (replay recorded landmarks, JSON), `FakeSource`, `record()` |

Voice: [[skills-desk]]. Camera: DESK_CAMERA_INDEX (config/.env) else CAMERA_INDEX. Tests: tests/test_desk.py + tests/fixtures/desk/.

## Jitter fixes (Dec 16)
- `gestures.py`: a hand missing < `GONE` (0.3 s) keeps its state (no pinch_end/pinch_start flicker when the GPU skips a frame); `end_all()` on stop.
- `eye.py` `EyeHands`: while the GPU is live, a late answer gives no hands instead of the OpenCV skin finder (mixing them made the cursor jump).
- In desk mode (`want_hands() == "always"`) the camera's hand control (open-palm hold) and camera_kit gesture shortcuts rest.
- Dec 21: the hub's GPU hand points arrive knuckle-first now ([[camera]] `tips_last`); before, the "index fingertip" was really the knuckle, so the cursor sat low and pinch compared knuckles.
