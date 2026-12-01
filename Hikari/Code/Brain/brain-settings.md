---
type: code
area: brain
path: brain/settings.py
summary: "Settings he can change by voice ('talk faster', 'be more casual', 'call me Ziad') or in the orb's right-click Settings window"
aliases: [settings.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/settings.py

Settings he can change by voice ("talk faster", "be more casual", "call me Ziad") or in the orb's right-click Settings window. Saved in memory/settings.json; config.py holds the defaults.

## Public names
- `defaults`
- `load`
- `threshold`
- `app_defaults`
- `app`
- `save`
- `microphones`
- `apply`
- `reset_all`
- `get`
- `voice_id`
- `speed`
- `prompt_lines`
- `change`
- `describe`

## Uses
`brain`

## Tests
`tests/test_settings_window.py`

## Lines
304

Part of [[Brain MOC]]
