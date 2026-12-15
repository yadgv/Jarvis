---
type: code
area: skills
path: skills/windows_control.py
summary: "More of the PC by voice: windows, running apps, power, Wi-Fi/Bluetooth, Recycle Bin, screenshots, winget installs, PC status"
aliases: [windows_control.py]
tags: [code, skills]
updated: 2026-12-09
---
# skills/windows_control.py

Windows only (other systems say so). Fixed calls only, never a typed command.

| Tool | Does | Asks first |
|---|---|---|
| `window_control` | list, focus, minimise/maximise/restore, snap left/right, next/previous monitor, show desktop (ctypes user32 + Win-key hotkeys) | no (Dec 15) |
| `close_app` | close (taskkill, `force` = /F) or list biggest apps (psutil). Never closes Windows/Hikari processes (`VITAL`) | force-close only (Dec 15) |
| `pc_power` | sleep, hibernate, restart, shut_down, sign_out (+ minutes), lock, cancel | immediate shutdown/restart/hibernate/sign out (timed 5+ min and sleep don't, Dec 15) |
| `wifi_bluetooth` | on/off/status via the WinRT Radios API in PowerShell (no admin) | Wi-Fi off |
| `pc_status` | battery, CPU, RAM, disk, uptime, Wi-Fi name | no |
| `empty_recycle_bin` | SHEmptyRecycleBinW | always |
| `take_screenshot` | all screens -> Pictures\Screenshots | no |
| `manage_apps` | winget search / install / uninstall / upgrade / list_updates / upgrade_all (exact id only) | install/uninstall/upgrade_all |
| `my_permissions` | says what's safe, asks first, never | no |

Needs `psutil` (in requirements.txt) for app lists and status. Tiers: [[brain-permissions]].

## Tests
`tests/test_more_control.py`

Part of [[Skills]]
