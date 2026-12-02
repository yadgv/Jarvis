---
type: code
area: root
path: pointer_overlay.py
summary: "Hikari's own pointer: a glowing arrow that glides across the screen to show him things, with a ring around what it points at and a short label"
aliases: [pointer_overlay.py]
tags: [code, root]
updated: 2026-12-02
---
# pointer_overlay.py

Hikari's own pointer: a glowing arrow that glides across the screen to show him things, with a ring around what it points at and a short label.

## Docstring (more)
It never touches his real mouse: it's a see-through, click-through window on
top of everything, run as its own small process (skills/pointer.py starts it
and sends one JSON command per line on stdin):

    {"cmd": "point", "x": 100, "y": 200, "w": 80, "h": 30, "label": "Save", "hold": 10}
    {"cmd": "hide"}
    {"cmd": "ping"}      (answers "pong" on stdout)
    {"cmd": "quit"}

Everything it prints goes to Hikari's log as "[pointer] window: ...".

Coordinates are real screen pixels (this process is DPI aware, like UI
Automation and the OCR boxes). Run it alone to see a demo: python pointer_overlay.py --demo

## Public names
- `say`
- `ease`
- `glide_path`
- `tip_for`
- `mix`
- `perimeter`
- `rounded`
- `palette`
- `toward`
- `Pointer` (class)
- `main`

## Lines
420

Part of [[PC Hikari]]

Dec 2: violet/gold Ultron look from [[theme]] (was cyan, then amber).
