---
type: code
area: skills
path: skills/pc_control.py
summary: "Control the computer by voice: open apps, volume, media keys, lock screen"
aliases: [pc_control.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/pc_control.py

Control the computer by voice: open apps, volume, media keys, lock screen.

## Docstring (more)
Windows uses the system's virtual media/volume keys (no extra packages).
On Linux (e.g. the Raspberry Pi) it uses amixer and playerctl when they're installed.
Apps are only opened from the APPS list in config.py or the Start menu's shortcuts,
so Hikari can't be talked into running arbitrary commands.

## Public names
- `open_app`
- `set_volume`
- `media`
- `lock_screen`

## Uses
`skills`, `skills.quick_actions`

## Tests
`tests/test_pc_control.py`

## Lines
182

Part of [[Skills]]
