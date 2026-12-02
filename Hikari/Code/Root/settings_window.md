---
type: code
area: root
path: settings_window.py
summary: "The Settings window: right-click the orb > Settings"
aliases: [settings_window.py]
tags: [code, root]
updated: 2026-12-02
---
# settings_window.py

The Settings window: right-click the orb > Settings...

## Docstring (more)
Everything here is saved in memory/settings.json (brain/settings.py) and is
used again the next time Hikari starts. Save applies it straight away, except
the microphone, which is picked when Hikari starts listening.

## Public names
- `SettingsWindow` (class)

## Uses
`audio`, `brain`

## Tests
`tests/test_settings_window.py`

## Lines
314

Part of [[PC Hikari]]

Colours come from [[theme]] (black/violet/gold, `// SECTION` mono headers).
