---
type: code
area: projector
path: projector/
summary: "Projector core: events bus, Scene/SceneObject, fullscreen display + Canvas, wall/desk mode registry"
aliases: [events.py, scene.py, display.py, modes.py]
tags: [code, projector]
updated: 2026-12-16
---
# projector/ (core)

- `events.py`: `Event`, `post`, `drain`, `subscribe`.
- `scene.py`: `Scene`, `SceneObject`.
- `display.py`: `Display` (30 fps; with the orb GUI it is a Toplevel of the GUI's Tk on the GUI thread via `attach(root)` from gui.py + a call queue; own Tk thread only without the GUI), `Canvas`, `RecordingCanvas`, `monitors`, `pick_monitor`, `dim`.
- `modes.py`: `Mode`, `register`, `start/stop/switch/toggle/status`, placeholders, `TestPattern`, auto-off.

Interface: [[Projector design]]. Tests: `tests/test_projector_core.py`. Voice: [[skills-projector]].
