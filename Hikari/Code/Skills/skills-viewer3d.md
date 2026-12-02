---
type: code
area: skills
path: skills/viewer3d.py
summary: "Hikari's own 3D viewer: shows the parts he designs in a holographic window"
aliases: [viewer3d.py]
tags: [code, skills]
updated: 2026-12-02
---
# skills/viewer3d.py

Hikari's own 3D viewer: shows the parts he designs in a holographic window.

## Docstring (more)
OpenSCAD still builds the part (in the background, no window); the STL it
makes is shown here instead of in OpenSCAD's own (dated) window. Drag to
rotate, right-drag to pan, scroll to zoom. The page draws it with WebGL in an
Edge/Chrome app window, so nothing new needs installing. "Open in OpenSCAD"
is a button on it (and a voice request) for editing the code by hand.

## Public names
- `info`
- `url`
- `window_open`
- `open_window`
- `show`
- `show_3d_model`
- `open_in_openscad`

## Uses
`skills`

## Tests
`tests/test_viewer3d.py`

## Lines
208

Part of [[Skills]]

Dec 2: violet/gold Ultron look from [[theme]] (was cyan, then amber).
