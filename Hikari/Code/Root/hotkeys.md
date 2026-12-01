---
type: code
area: root
path: hotkeys.py
summary: "Keyboard shortcuts that work from any app (Settings > Look to change them)"
aliases: [hotkeys.py]
tags: [code, root]
updated: 2026-12-01
---
# hotkeys.py

Keyboard shortcuts that work from any app (Settings > Look to change them).

## Docstring (more)
ctrl+alt+j   type to Hikari: opens the text box with the cursor in it
  ctrl+alt+h   show or hide the whole text panel next to the orb

Written like "ctrl+alt+j", "ctrl+shift+space" or "f8". Uses pynput (already
needed for F9 dictation); does nothing if it isn't installed.

## Public names
- `really_held`
- `normal`
- `to_pynput`
- `pick`
- `start`
- `stop`

## Tests
`tests/test_hotkeys.py`

## Lines
121

Part of [[PC Hikari]]
