---
type: code
area: hub
path: hub/hub_projector.py
summary: "Projector + desk hand tracking on the hub (projector on HDMI, webcam on USB): full screen window, hands from the Eye's GPU points, voice, PC forward"
aliases: [hub_projector.py]
tags: [code, hub, projector, desk]
updated: 2026-12-16
---
# hub/hub_projector.py

ziad's projector and webcam plug into the main Nano, so the [[projector-core]] window and [[projector-desk]] run here.

- `HubProjector(eye, folder, log, say, pc_token)` built in [[hub-nano_hub]]; first use sets `HIKARI_HUB_SIDE=1`, `display.SOLE_SCREEN` (the only screen = the projector, full screen), DISPLAY `:0` + XAUTHORITY (`find_display`), and registers a desk-mode factory using a `DeskTracker` fed by the Eye.
- Hands: `projector/desk/eye.py`: `EyeSource` (the Eye's newest frame; never opens the camera; keeps the Eye fast), `EyeHands` (GPU poseNet hand points from [[hub-gpu_vision]] -> `Hand`, pinch works; else OpenCV skin finder), `want_hands(eye, on)` -> `"always"` so camera.py asks the GPU for hands with no body in view.
- Voice: `handle(text)` reuses `parse()` + tools from skills/projector.py and skills/desk.py (loaded by file, not the skills package). In `Hub.answer` as `_projector_cmd`, before the camera commands. 'desk mode' turns the camera on.
- PC: `config.PROJECTOR_ON_HUB` (default on) makes PC projector/desk tools and Ctrl+Alt+P call `room_hub.projector()` -> `POST /projector` (pairing token, [[hub-phone_api]] `"PC POST /x"` routes).
- Install: `python3.8-tk` (install_nano.sh). Calibration saved in ~/.jarvis-hub/desk_calibration.json.
- Not on the hub yet: desk apps by voice (skills/projector_apps.py still runs on the PC). Tests: tests/test_hub_projector.py.

- Dec 16: projector display runs at 20 fps on the hub (was 30); the wall plays its video with the GPU decoder ([[projector-wall]]).
