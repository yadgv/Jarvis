---
type: note
tags: [architecture, projector, interface]
summary: "Projector core interface (events, scene, canvas, display, modes) that wall/, desk/ and apps/ code against"
updated: 2026-12-16
---
# Projector design

The PC drives the projector as a second screen (Windows: Win+P > Extend). Two modes: **wall** (projector on the wall: ambient scenes, Minecraft music art) and **desk** (pointed down at the desk, camera looks down, hands are tracked, projected objects can be grabbed and moved). Plan: [[Projector and camera]].

## Folders and owners
| Folder | What |
|---|---|
| `projector/` events, scene, display, modes | core (this note), [[projector-core]] |
| `projector/wall/` | wall scenes + music art |
| `projector/desk/` | hand tracking + camera-projector calibration |
| `projector/apps/` | desk objects (apps you move with your hands) |
| `skills/projector.py` | voice tools, [[skills-projector]] |

## Interface (stable; add, don't change)
All coordinates are **normalized 0..1 in projector space** (x of width, y of height). Colours are `'#rrggbb'`. Black = no light.

**Events** (`projector/events.py`): `Event(kind, x, y, hand_id=0, t=None, data=None)`; kinds `hand_move, pinch_start, pinch_move, pinch_end, tap, fist, open_palm`. `events.post(ev)` is thread-safe (hand tracker thread). The display drains the queue each frame (hand_move bursts merged to the newest per hand) and calls `scene.dispatch` **on the display thread**, so objects need no locks. `events.subscribe(fn)` = raw listener.

**Scene** (`projector/scene.py`): `SceneObject(x=0, y=0, w=0.1, h=0.1, id=None)`: `id`, `x,y,w,h`, `visible`, `z`; override `draw(canvas)`, `hit_test(x,y)` (default bbox), `on_event(ev) -> bool` (True = used), `update(dt)`. `Scene`: `add(obj)`, `remove(obj_or_id)`, `find(id)`, `objects` (z order), `clear()`, `dispatch(ev)` (topmost hit first, falls through on False; after `pinch_start` that hand's `pinch_move`/`pinch_end` go to the same object until released), `update(dt)`, `draw_all(canvas)`, `on_event(fn)` scene-wide listener. A crashing object is logged and skipped.

**Canvas** (`projector/display.py`): `rect(x,y,w,h,color,fill=None,width=2,radius=0)`, `circle(cx,cy,r,...)` (r = fraction of height), `line(x1,y1,x2,y2,color,width)`, `polyline(points,color,width,closed,fill)`, `text(x,y,s,size=0.04,color,align='center'|'left'|'right',bold)` (size = fraction of height, y = middle), `image(x,y,w,h,src)` (path or PIL image, cached). `width`, `height` (px), `aspect`. Brightness is applied by the canvas. `RecordingCanvas` has the same methods and records `.ops` (tests).

**Display**: borderless, topmost, black, fullscreen on the projector monitor, ~30 fps on its own Tk thread. Each frame: drain events → `mode.update(dt)` → `scene.update(dt)` → `scene.draw_all` → `mode.draw_overlay`. Esc closes it. No second screen = a 960x540 preview window on the main screen (he's told). `display.monitors()`, `pick_monitor(choice)`, `monitor_rect()`.

**Modes** (`projector/modes.py`): subclass `modes.Mode` (`name`, `title`, `start(scene)`, `stop()`, `update(dt)`, `draw_overlay(canvas)`). Register with `modes.register("wall", Cls)` or `MODE = Cls` in `projector/wall/__init__.py` / `projector/desk/__init__.py` (imported lazily; missing or broken = built-in placeholder, clock only). `start(name=None)` (None = last mode, saved in `memory/projector.json`), `stop()`, `switch()`, `toggle()`, `current()`, `current_name()`, `scene()`, `status()`, `set_brightness(pct)`, `test_pattern(on)`, `touch()` (resets auto-off).

## Voice, hotkey, settings
- "wall mode", "desk mode", "projector on/off", "what mode is the projector in", "projector test", "dim the projector", "projector to 40%", "which screen is the projector": no model (brain/offline.py → `skills/projector.parse`).
- Ctrl+Alt+P = projector on/off ([[hotkeys]], `projector_key`).
- Settings window > Projector: screen (automatic = first non-main screen), brightness %, auto off (minutes with no hands, no projector command and no PC input; default 90, 0 = never), shortcut, Test pattern button. Keys `projector_monitor`, `projector_brightness`, `projector_auto_off`, `projector_key` in memory/settings.json ([[brain-settings]]).
