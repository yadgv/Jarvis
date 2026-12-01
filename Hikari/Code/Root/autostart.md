---
type: code
area: root
path: autostart.py
summary: "Start Hikari when you log in to Windows"
aliases: [autostart.py]
tags: [code, root]
updated: 2026-12-01
---
# autostart.py

Start Hikari when you log in to Windows.

## Docstring (more)
python autostart.py on       start the widget at every login
    python autostart.py off      stop doing that
    python autostart.py          show whether it's on

It puts a small Hikari.vbs file in your Startup folder that runs gui.py with
pythonw (no console window). Turning it off just deletes that file. You can
also untick "Start with Windows" in the widget's right-click menu, or turn it
off in Task Manager > Startup apps.

## Public names
- `startup_folder`
- `shortcut_path`
- `windowless_python`
- `script`
- `is_on`
- `turn_on`
- `turn_off`
- `set_on`

## Tests
`tests/test_autostart.py`

## Lines
101

Part of [[PC Hikari]]
