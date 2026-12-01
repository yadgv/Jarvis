---
type: note
tags: [architecture, pc]
summary: "The Windows app: entry points, folders, ports"
updated: 2026-12-01
---
# PC Hikari

- Entry: [[main]] (voice loop); GUI orb [[gui]]; settings window [[settings_window]]
- Folders: `audio/` [[Audio MOC]], `brain/` [[Brain MOC]], `skills/` [[Skills]], root files [[Root files MOC]]
- Runs with Store Python 3.13 from VS Code; app shortcut via [[install_app]]; start with Windows via [[autostart]]
- Log: `jarvis.log`. Self-update: [[updater]]
- Pairs with [[Room hub]] on TCP 47330 / UDP 47331 ([[room_hub]])
