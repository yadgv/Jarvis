---
type: code
area: skills
path: skills/layouts.py
summary: "Window layouts: save/restore named layouts, 'last session' autosave, 'where was I?'"
aliases: [layouts.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/layouts.py

Window layouts: save where his windows are, and put them back.

## Docstring (more)
"Save this layout as study"        "Restore my study layout" / "load the coding layout"
    "List my layouts"                  "Delete the gaming layout"
    "Restore my last session"          "Where was I?" / "what was I working on?"

A layout is each open window's app, title, place and size (memory/layouts.json).
Restoring moves the windows that are open back into place and opens the apps
that aren't (their .exe, as saved), then places those too once they appear.
Every LAYOUT_AUTOSAVE_MIN minutes the open windows are kept as "last session",
so after a restart or a break he can say "restore my last session" or ask
"where was I?". Windows only; Hikari's own windows are never saved.

## Public names
- `window_layout`
- `where_was_i`
- `match`
- `snapshot`
- `start`
- `parse`

Tests: tests/test_pc_wave2.py. Data: memory/layouts.json.

## Lines
312

Part of [[Skills]]
