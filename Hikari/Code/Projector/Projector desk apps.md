---
type: code
area: projector
path: projector/apps/
summary: "Desk mode apps: 19 hand-movable glowing objects (notes, timers, holograms, ruler, sketch-to-shape...), voice add/remove, saved desk layouts"
aliases: [projector-apps, Desk apps]
tags: [code, projector, desk]
updated: 2026-12-16
---
# Projector desk apps (projector/apps/)

Things projected on the desk in desk mode that he moves and uses with his hands. Built on [[projector-core]] (`SceneObject`, `Event`, Canvas). Voice: [[skills-projector_apps]]. Tests: `tests/test_desk_apps.py` (synthetic hand events, no camera).

## Gestures (every app, `base.py` DeskObject)
- Pinch the title bar and move = drag (apps that don't use their body: pinch anywhere).
- Pinch the bottom-right corner and pull = resize. Pinch with two hands and pull apart = scale.
- Tap or pinch the x = remove. Tap the body = the app's action. Fist over an app = its "clear" (sketch, to-do ticked items, stopwatch reset, ruler removes itself).

## Apps (`registry.KINDS`)
| kind | file | what |
|---|---|---|
| sticky, todo, label | notes.py | note (colours), to-do (tap ticks), big glowing title text |
| timer, stopwatch, pomodoro | timers.py | ring timers; tap pauses; Hikari says when done; pomodoro 25/5, every 4th break 15 |
| clock, weather, calendar | info.py | analog/digital (tap), weather icon + temp, next 24 h events |
| music, photo, web | media.py | now playing + prev/play/next taps, picture frame, link card (tap opens on PC) |
| draw | drawing.py + shapes.py | fingertip sketch pad, pens, undo; "shapes" snaps strokes to line/circle/triangle/rectangle/polygon |
| model | model3d.py | glowing wireframe holograms: arc reactor, gear, sphere, globe, cube, torus, icosahedron, pyramid, cylinder, helix, engine, chip, or any STL (CAD parts). Pinch to spin, tap = auto-spin |
| ruler, grid | measure.py | stretch a ruler between fingers (cm + angle); cutting-mat grid with 30/45/60 guides |
| calculator, dice, coin | tools.py | tap keys; tap to roll/flip |

## How it fits
- `desk.py` `get_desk()`: the one Desk. Keeps apps in its own Scene and mirrors them into `modes.scene()` while desk mode is on (display hook `Desk.sync`), so voice adds made with the projector off appear when desk mode starts. Desk mode can also call `get_desk().attach(scene)`.
- Layouts: `memory/desk_layouts.json` (`save_layout`, `load_layout`, `layouts`, `delete_layout`); current desk autosaved as "last desk" and brought back on start.
- `hooks.py`: live data and PC actions (weather, now_playing, events, media, announce, open_url). Fetches run in a background thread so a slow network never stalls a frame; swap with `hooks.set(name, fn)`.
- Real sizes for the ruler/grid: `PROJECTOR_DESK_W_CM` / `PROJECTOR_DESK_H_CM` in config (default 60 x 34 cm).
- `_compat.py` falls back to local look-alikes if the core is missing (it's merged now, so the real classes are used).
