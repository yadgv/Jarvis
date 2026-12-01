---
type: code
area: skills
path: skills/ui_automation.py
summary: "Tier 2 of PC control: read an app's buttons and boxes as text and use them by name, through Windows UI Automation (the accessibility API screen reader"
aliases: [ui_automation.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/ui_automation.py

Tier 2 of PC control: read an app's buttons and boxes as text and use them by name, through Windows UI Automation (the accessibility API screen readers use). No screenshots: a list of control names costs a few hundred tokens and the normal chat model can drive it, where a screenshot task needs the bigger model and several images.

## Docstring (more)
Works with most Windows apps (Settings, Explorer, Apple Music, Spotify, Office,
browsers' own buttons). Some apps draw everything themselves and show nothing;
then Hikari falls back to use_computer (screenshots).

Needs: pip install uiautomation (Windows only).

## Public names
- `find_window`
- `list_controls`
- `app_controls`
- `play_in_app`
- `play_library_playlist`

## Uses
`skills`, `skills.quick_actions`

## Lines
434

Part of [[Skills]]
