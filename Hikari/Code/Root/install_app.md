---
type: code
area: root
path: install_app.py
summary: "Make Hikari an app you can open: a 'Hikari' shortcut on the Desktop and in the Start menu, with the orb as its icon"
aliases: [install_app.py]
tags: [code, root]
updated: 2026-12-01
---
# install_app.py

Make Hikari an app you can open: a "Hikari" shortcut on the Desktop and in the Start menu, with the orb as its icon. It opens the widget (gui.py) with no console window; everything that would have printed goes to jarvis.log.

## Docstring (more)
python install_app.py            add the shortcuts (asks about starting at login)
    python install_app.py --login    ...and start Hikari when you log in too
    python install_app.py remove     take the shortcuts away

Run it once with the same Python you run Hikari with (python3.13 on this PC).
Pin it to the taskbar by right-clicking the Start menu entry.

## Public names
- `start_menu_folder`
- `desktop_folder`
- `make_icon`
- `shortcut_values`
- `make_shortcut`
- `install`
- `remove`

## Lines
146

Part of [[PC Hikari]]
